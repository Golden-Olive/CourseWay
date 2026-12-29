"""사전 저장 (사전 데이터 파이프라인 trackjobs·roadmaps 단계): 요청 때 AI로 만들던 것을 미리 만들어 DB에 저장

backend 폴더에서 실행:
    python -m app.batch.prebuild trackjobs              # 트랙 선택 → 직업 추천 + 이유
    python -m app.batch.prebuild roadmaps --dry-run     # 저장할 개수와 7단계 예상 비용만 (AI·저장 없음)
    python -m app.batch.prebuild roadmaps --limit 10    # 10개만
    python -m app.batch.prebuild roadmaps               # 저장 안 한 것 전부
- 이미 저장한 것은 건너뜀 → 끊겨도 다시 실행하면 이어서 함
- 7단계에서 AI 호출이 실패한 로드맵은 저장하지 않음 (다시 실행하면 그것만 다시 만듦)
- 순서: 트랙 세트를 맞춘 뒤(app.batch.sync_combos --save)에 실행
"""
import argparse
import logging
from itertools import combinations
from types import SimpleNamespace

from app.batch.base_data import BaseDataWriter
from app.batch.course_summarizer import CourseSummarizer
from app.batch.semester_filler import SemesterFiller
from app.batch.track_combos import COMBO_SIZE
from app.crag.config import CRAGConfig
from app.crag.llm import OpenAILLM
from app.helpers.failure_log import record_failure
from app.repositories.roadmap_repository import create_roadmap_repository
from app.repositories.track_catalog import DEPARTMENT, TRACK, load_track_catalog, track_kind
from app.roadmap.factory import build_combo_roadmap_builder, build_track_job_recommender, default_combo_store


class CheckedLLM:
    """AI 호출 실패(오류, 빈 답)를 세는 껍데기 → 실패한 결과는 저장하지 않으려고"""

    def __init__(self, llm):
        self._llm = llm
        self.failed = 0

    def chat(self, *args, **kwargs):
        return self._llm.chat(*args, **kwargs)

    def chat_json(self, prompt: str) -> dict:
        try:
            result = self._llm.chat_json(prompt)
        except Exception:
            self.failed += 1
            raise
        if not result:
            self.failed += 1
        return result


def selectable_sets(catalog) -> list[tuple]:
    """트랙 화면에서 고를 수 있는 세트: 전공 트랙 2개 + 학과 1개"""
    major = {code: t for code, t in catalog.tracks.items() if catalog.is_major(code)}
    pairs = combinations(sorted(c for c, t in major.items() if track_kind(t.name) == TRACK), COMBO_SIZE)
    return [*pairs, *((c,) for c, t in major.items() if track_kind(t.name) == DEPARTMENT)]


def prebuild_track_jobs(recommender, catalog) -> dict:
    count = {"세트": 0, "새로 저장": 0, "이미 있음": 0, "실패": 0}
    sets = selectable_sets(catalog)
    for i, codes in enumerate(sets, 1):
        names = " + ".join(catalog.tracks[c].name for c in codes)
        print(f"({i}/{len(sets)}) {names}", flush=True)
        count["세트"] += 1
        try:
            report = recommender.recommend(list(codes))
        except Exception as e:
            print(f"    실패: {e}")
            record_failure("prebuild", f"트랙 추천 {names}", e)
            count["실패"] += 1
            continue
        count["이미 있음" if report.cached else "새로 저장"] += 1
    return count


def missing_roadmaps(repo, store, catalog, jobs) -> list:
    """→ [(직업, 세트)] 저장한 로드맵이 없는 것 (고를 수 없는 트랙이 든 세트는 뺌)"""
    return [(job, combo) for job in jobs for combo in store.list_combos(job.id)
            if all(catalog.is_major(c) for c in combo.track_codes) and not repo.has_job_roadmap(job.id, combo.rank)]


def estimate(todo, builder, filler) -> dict:
    """AI 호출 없이 1~6단계를 만들어 보고 7단계 예상 비용 계산"""
    count = {"저장할 로드맵": len(todo), "7단계를 쓰는 로드맵": 0, "AI 호출": 0, "예상 비용(달러)": 0.0}
    for job, combo in todo:
        roadmap = builder.build(job, combo.key)
        report = SimpleNamespace(placements=roadmap.placements, reasons=roadmap.reasons, duties=[], fills=[])
        gaps = filler.gaps(job, report)
        if gaps:
            count["7단계를 쓰는 로드맵"] += 1
            count["AI 호출"] += len(gaps)
            count["예상 비용(달러)"] += filler.estimate(gaps)[2] or 0.0
    count["예상 비용(달러)"] = round(count["예상 비용(달러)"], 2)
    return count


def prebuild_roadmaps(todo, builder, store, llm, base_data=None) -> dict:
    count = {"대상": len(todo), "저장": 0, "실패": 0}
    for i, (job, combo) in enumerate(todo, 1):
        name = f"{job.name} / {' + '.join(combo.track_names)}"
        print(f"({i}/{len(todo)}) {name}", flush=True)
        before = llm.failed
        try:
            roadmap = builder.build(job, combo.key)
            if llm.failed > before:
                raise RuntimeError("7단계 AI 호출 실패")
            if base_data is not None:
                base_data.ensure(course_codes=list(roadmap.placements))
            store.save_combo_roadmap(roadmap)
        except Exception as e:
            print(f"    실패: {e}")
            record_failure("prebuild", f"로드맵 {name}", e)
            count["실패"] += 1
            continue
        count["저장"] += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="추천 이유·로드맵 사전 저장")
    parser.add_argument("step", choices=["trackjobs", "roadmaps"])
    parser.add_argument("--dry-run", action="store_true", help="roadmaps: 개수와 예상 비용만")
    parser.add_argument("--limit", type=int, help="roadmaps: 앞에서 N개만")
    parser.add_argument("--job", help="roadmaps: 직업 1개만")
    args = parser.parse_args()
    if args.dry_run and args.step != "roadmaps":
        parser.error("--dry-run은 roadmaps에서만 씀")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")

    repo, catalog, config = create_roadmap_repository(), load_track_catalog(), CRAGConfig()
    if args.step == "trackjobs":
        base_data = BaseDataWriter(summarizer=CourseSummarizer())
        count = prebuild_track_jobs(build_track_job_recommender(repo, config, base_data=base_data), catalog)
    else:
        store = default_combo_store(repo, catalog)
        jobs = [j for j in repo.list_jobs() if not args.job or j.name == args.job]
        if args.job and not jobs:
            raise SystemExit(f"직업을 찾을 수 없습니다: {args.job}")
        todo = missing_roadmaps(repo, store, catalog, jobs)[:args.limit]
        print(f"저장 안 한 로드맵: {len(todo)}개")
        if args.dry_run:
            builder = build_combo_roadmap_builder(repo, config, combo_store=store, with_filler=False)
            count = estimate(todo, builder, SemesterFiller(catalog, model=config.llm_model))
        else:
            llm = CheckedLLM(OpenAILLM(model=config.llm_model))
            builder = build_combo_roadmap_builder(repo, config, llm=llm, combo_store=store)
            count = prebuild_roadmaps(todo, builder, store, llm, BaseDataWriter(summarizer=CourseSummarizer()))
    print("\n" + "\n".join(f"{k}: {v}" for k, v in count.items()))


if __name__ == "__main__":
    main()
