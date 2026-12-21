"""검색 색인 만들기 (별칭 사전 + 이름 임베딩) — 한 번만 돌리면 됨, 과목·직업이 바뀌면 다시

backend 폴더에서 실행:
    python -m app.search.index_build              # 별칭(LLM) + 임베딩 만들기
    python -m app.search.index_build --no-alias   # 별칭 없이 임베딩만 (LLM 안 씀)
    python -m app.search.index_build --rebuild    # 이미 만든 별칭도 버리고 처음부터

- 이름은 DB에서 읽음 (과목·직업·트랙·직무). 과목 설명은 지식그래프 파일에서 읽음
- 별칭: 과목마다 학생들이 부르는 줄임말·다른 표현을 LLM이 한 번만 만듦 (예: 캡디, OS, 디비)
  - 이미 만든 과목은 다시 만들지 않음 (새로 생긴 과목만 LLM 호출) → 비용 거의 없음
  - 다른 과목 이름과 똑같은 별칭은 버림 (이름 찾기를 가로채지 않게)
- 임베딩: 이름(+별칭) 벡터, 과목·직업은 이름+설명 벡터도 만듦. 약 1,350개 → 1센트 미만
- 결과: output/search_index/ (서버가 켜질 때 읽음, 서버를 다시 켜야 반영)
"""
import argparse
import logging

import numpy as np

from app.crag.config import CRAGConfig
from app.crag.interfaces import LLM
from app.crag.llm import OpenAILLM
from app.repositories.db_search_repository import DBSearchRepository
from app.repositories.roadmap_repository import create_db_engine
from app.repositories.search_repository import SearchRepository

from .sources.graph_lookup import GraphLookup
from .understand.embedder import Embedder, OpenAIEmbedder
from .understand.entity_index import KindIndex, SearchIndex
from .understand.resolver import name_key

logger = logging.getLogger(__name__)

ALIAS_BATCH = 30
MAX_ALIASES = 4
DESC_CHARS = 200

ALIAS_PROMPT = (
    "한성대학교 과목 이름마다, 학생들이 실제로 부르는 줄임말·통칭·영어 이름을 최대 4개씩 쓴다.\n"
    "- 확실한 것만 쓸 것 (예: 운영체제 → OS, 운체 / 캡스톤디자인 → 캡디 / 데이터베이스 → DB, 디비). 모르면 빈 목록\n"
    "- 과목 이름 자체나 공백만 다른 것은 쓰지 말 것. 다른 과목과 헷갈릴 말은 쓰지 말 것\n"
    "- 과목 이름은 아래 목록 그대로 키로 쓸 것\n\n"
    "과목 목록:\n{names}\n\n"
    '형식: {{"과목 이름": ["별칭", ...], ...}}'
)


def make_aliases(llm: LLM, names: list[str], all_keys: set[str]) -> dict[str, list[str]]:
    """과목 이름 → 별칭 (LLM). 쓸 수 없는 별칭은 버림"""
    out: dict[str, list[str]] = {}
    for i in range(0, len(names), ALIAS_BATCH):
        batch = names[i:i + ALIAS_BATCH]
        try:
            r = llm.chat_json(ALIAS_PROMPT.format(names="\n".join(f"- {n}" for n in batch)))
        except Exception as e:
            logger.warning("    별칭 만들기 실패 (%d~%d번째), 건너뜀: %s", i + 1, i + len(batch), e)
            continue
        for name in batch:
            good, seen = [], {name_key(name)}
            for a in r.get(name) or []:
                a = str(a).strip()
                k = name_key(a)
                if 2 <= len(k) <= 20 and k not in seen and k not in all_keys:
                    good.append(a)
                    seen.add(k)
            out[name] = good[:MAX_ALIASES]
        logger.info("    별칭 %d/%d", min(i + ALIAS_BATCH, len(names)), len(names))
    return out


def _vectors(embedder: Embedder, texts: list[str]) -> np.ndarray:
    return np.asarray(embedder.embed(texts), dtype=np.float32)


def build_index(repo: SearchRepository, llm: LLM | None, embedder: Embedder, graph: GraphLookup,
                old: SearchIndex | None = None) -> SearchIndex:
    jobs = {j.name: j for j in repo.list_jobs()}
    sets = {
        "course": sorted(set(repo.list_course_names())),
        "job": sorted(jobs),
        "track": sorted(set(repo.list_track_names())),
        "duty": sorted(set(repo.list_duty_names())),
    }
    index = SearchIndex(embedder.model, embedder.dimensions)

    # 과목 설명 (지식그래프 과목 개요)
    overview = {}
    for name in sets["course"]:
        for code in graph.codes(name):
            if text := graph.descriptions.get(code):
                overview[name] = text
                break

    for kind, names in sets.items():
        aliases: dict[str, list[str]] = {}
        if kind == "course":
            kept = (old.kind("course").aliases if old and old.kind("course") else {})
            aliases = {n: kept[n] for n in names if n in kept}                     # 이미 만든 별칭은 그대로
            todo = [n for n in names if n not in aliases]
            if llm is not None and todo:
                keys = {name_key(n) for n in names}
                logger.info("  과목 별칭 만들기: 새로 %d개 (이미 있음 %d개)", len(todo), len(aliases))
                aliases.update(make_aliases(llm, todo, keys))
        name_texts = [n + (" / " + ", ".join(aliases[n]) if aliases.get(n) else "") for n in names]
        logger.info("  %s 임베딩 %d개", kind, len(names))
        name_vecs = _vectors(embedder, name_texts)
        desc_vecs = None
        if kind == "course":
            desc_texts = [f"{n}: {overview[n][:DESC_CHARS]}" if n in overview else name_texts[i] for i, n in enumerate(names)]
        elif kind == "job":
            desc_texts = [f"{n}: {(jobs[n].description or '')[:DESC_CHARS]}" if jobs[n].description else name_texts[i] for i, n in enumerate(names)]
        else:
            desc_texts = []
        if desc_texts:
            desc_vecs = _vectors(embedder, desc_texts)
        index.kinds[kind] = KindIndex(names, {n: a for n, a in aliases.items() if a}, name_vecs, desc_vecs)
    return index


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-alias", action="store_true", help="별칭을 만들지 않음 (LLM 안 씀)")
    ap.add_argument("--rebuild", action="store_true", help="이미 만든 별칭도 버리고 처음부터")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    repo = DBSearchRepository(create_db_engine())
    llm = None if args.no_alias else OpenAILLM(model=CRAGConfig().llm_model)
    old = None if args.rebuild else SearchIndex.load()
    index = build_index(repo, llm, OpenAIEmbedder(), GraphLookup(), old)
    index.save()
    for kind, k in index.kinds.items():
        print(f"{kind}: 이름 {len(k.names)}개, 별칭 있는 이름 {len(k.aliases)}개")
    print("저장: output/search_index/ (서버를 다시 켜면 반영)")


if __name__ == "__main__":
    main()
