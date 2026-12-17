"""과목 설명 요약 (DB courses.description에 넣기 직전에 짧게 줄임)

- 그래프 파일의 원래 설명(overview)은 그대로 두고, DB에만 짧은 설명을 넣음
- 이미 짧은 설명(max_chars 이하)은 LLM 없이 그대로 씀
- LLM은 과목 여러 개를 한 번에 요약 (batch_size개씩) → 호출 수를 줄임
- 이미 DB에 요약이 저장된 과목은 다시 요약하지 않고 DB 값을 씀 (base_data.BaseDataWriter가 먼저 확인)
- 한 번 요약한 결과는 캐시 파일에도 저장해 두고 다시 씀 (원래 설명이 바뀌면 다시 요약)
    캐시: backend/output/work/course_summary.jsonl  {"code", "hash", "summary"}
- LLM이 빠뜨리거나 너무 길게 쓰거나 키가 없으면: 원래 설명을 문장 단위로 잘라서 씀
"""
import hashlib
import json
import logging
import re
from pathlib import Path

from app.helpers.config import GRAPH_DIR

logger = logging.getLogger(__name__)

DEFAULT_CACHE = GRAPH_DIR / "work" / "course_summary.jsonl"


def _hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def cut(text: str, max_chars: int) -> str:
    """LLM 없이 줄이기: 문장 단위로 max_chars까지, 첫 문장도 길면 글자로 자르고 …"""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?。])\s+", text.strip()) if s.strip()]
    out = ""
    for s in sentences:
        if len(out) + len(s) + (1 if out else 0) > max_chars:
            break
        out = f"{out} {s}" if out else s
    return out or text.strip()[: max_chars - 1].rstrip() + "…"


class CourseSummarizer:
    PROMPT = (
        "아래 대학 과목 설명을 과목마다 한국어 한두 문장, {max_chars}자 이내로 요약해.\n"
        "- 설명에 없는 내용은 넣지 말 것\n"
        "- '본 과목은' 같은 머리말 없이 무엇을 배우는지 위주로\n"
        "- 모든 과목 코드를 빠짐없이 그대로 돌려줄 것\n\n"
        "{items}\n\n"
        '형식: {{"summaries": [{{"code": "과목코드", "summary": "요약"}}]}}'
    )

    def __init__(self, llm=None, max_chars: int = 100, batch_size: int = 20, cache_path: Path = DEFAULT_CACHE):
        self._llm = llm                 # 없으면 처음 요약할 때 만듦 (키가 없으면 자르기로 대신함)
        self._max = max_chars
        self._batch = batch_size
        self._cache_path = Path(cache_path)
        self._cache: dict[str, dict] | None = None

    @property
    def max_chars(self) -> int:
        return self._max

    def is_short(self, text: str | None) -> bool:
        """이미 요약된 길이인지 (LLM 요약이 조금 길게 나올 수 있어서 1.5배까지 인정)"""
        return bool(text) and len(text) <= self._max * 1.5

    # ------------------------------------------------------------------
    # 과목 목록(base_data의 dict) → description을 요약으로 바꾼 새 목록
    # ------------------------------------------------------------------
    def apply(self, courses: list[dict]) -> list[dict]:
        self._load_cache()
        todo = []
        for c in courses:
            text = (c.get("description") or "").strip()
            hit = self._cache.get(c["code"])
            if len(text) > self._max and not (hit and hit["hash"] == _hash(text)):
                todo.append(c)
        if todo:
            self._summarize(todo)
        result = []
        for c in courses:
            text = (c.get("description") or "").strip()
            if len(text) > self._max:
                text = self._cache[c["code"]]["summary"]
            result.append({**c, "description": text or None})
        logger.info("    [과목 요약] %d개 중 새로 요약 %d개 (나머지는 짧거나 캐시 사용)", len(courses), len(todo))
        return result

    def _summarize(self, courses: list[dict]) -> None:
        llm = self._get_llm()
        for i in range(0, len(courses), self._batch):
            chunk = courses[i:i + self._batch]
            got: dict[str, str] = {}
            if llm is not None:
                items = "\n".join(f"[{c['code']}] {c['name']}: {c['description']}" for c in chunk)
                try:
                    res = llm.chat_json(self.PROMPT.format(max_chars=self._max, items=items))
                    got = {
                        str(s.get("code", "")).strip(): str(s.get("summary", "")).strip()
                        for s in res.get("summaries") or [] if isinstance(s, dict)
                    }
                except Exception as e:
                    logger.warning("    [과목 요약] LLM 실패, 자르기로 대신함: %s", e)
            for c in chunk:
                text = c["description"].strip()
                summary = got.get(c["code"], "")
                if not self.is_short(summary):
                    summary = cut(text, self._max)     # 빠뜨렸거나 너무 길면 자르기
                self._cache[c["code"]] = {"code": c["code"], "hash": _hash(text), "summary": summary}
        self._save_cache()

    def _get_llm(self):
        if self._llm is None:
            try:
                from app.crag.config import CRAGConfig
                from app.crag.llm import OpenAILLM
                self._llm = OpenAILLM(model=CRAGConfig().llm_model)
            except RuntimeError as e:          # OPENAI_API_KEY 없음
                logger.warning("    [과목 요약] LLM을 못 만들어서 자르기로 대신함: %s", e)
                return None
        return self._llm

    def _load_cache(self) -> None:
        if self._cache is not None:
            return
        self._cache = {}
        if self._cache_path.exists():
            with open(self._cache_path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        self._cache[r["code"]] = r

    def _save_cache(self) -> None:
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._cache_path, "w", encoding="utf-8") as f:
            for r in self._cache.values():
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
