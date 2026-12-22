"""미리 분석 배치 (warm, 선택): 직업마다 분석만 미리 해 둠 — 로드맵은 만들지 않음 (요청 때 실시간)

하는 일: 상상로드 서비스의 analyze_job을 직업마다 부름 (서버·테스트 화면과 같은 코드)
    직업 → [A] 직무 목록 → job_duties 저장
         → 직무마다 [B] 관련 과목 (CRAG) → duty_courses 저장
         → 트랙 세트 전부 + 추천 이유 → job_track_matches 저장 (직업 쪽 칸)
왜: 처음 고르는 사람이 직업 분석(약 45초)을 기다리지 않게 미리 채워 둠 (안 돌려도 요청 때 똑같이 분석함)
* 로드맵(1~7단계)은 여기서 안 만듦: 세트를 고르는 요청이 오면 그때 만들고 저장 (1위 세트도 같음)
* 저장 직전에 결과가 가리키는 과목의 요약·권장 학기·선수 과목을 보충 (base_data.BaseDataWriter, 기준 데이터는 팀원 적재 명령)
* 직업 목록(jobs)은 먼저 python -m app.job_import 로 넣어 둬야 함
* 부품 조립은 app/roadmap/factory.py (예전에 이 파일에 있던 build_* 함수도 거기로 옮김, 아래에서 다시 내보냄)

backend 폴더에서 실행:
    python -m app.batch.build_links                         # 전체 직업
    python -m app.batch.build_links --job "인공지능 개발자"   # 직업 1개
    python -m app.batch.build_links --graph-only             # 지금 그래프에 있는 직업만 (시험 그래프로 테스트할 때)
    python -m app.batch.build_links --sample 5               # 그래프에 있는 직업 중 랜덤 5개
    python -m app.batch.build_links --sample 5 --seed 42     # 같은 5개를 다시 뽑고 싶을 때
    python -m app.batch.build_links --out-dir output/roadmap2  # 결과 폴더 바꾸기 (기본: output/roadmap)
    python -m app.batch.build_links --finder crag            # [A]를 CRAG 방식으로 (설정 대신 이번만)
    python -m app.batch.build_links --linker graph           # [B]를 그래프만으로 (설정 대신 이번만)

이미 분석된 직업·직무는 건너뛰므로 여러 번 실행해도 됨
끝나면 결과를 output/roadmap/직업이름.json에 직업마다 저장 (직업 → 직무 → 과목 + 트랙 세트 + 이유)
"""
import argparse
import logging
import random
from pathlib import Path

from app.repositories.graph_repository import NodeType, get_graph
from app.repositories.roadmap_repository import create_roadmap_repository
from app.roadmap.factory import (  # noqa: F401  (예전 import 자리 유지: 서버 deps, tests가 여기서 가져감)
    build_combo_roadmap_builder, build_duty_finder, build_duty_linker, build_job_builder, build_service,
    build_track_job_recommender, default_combo_store,
)

from .base_data import BaseDataWriter
from .config import BATCH_CONFIG, RetrievalMode
from .course_summarizer import CourseSummarizer
from .result_writer import DEFAULT_RESULT_DIR, write_result

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="직업별 분석 미리 해 두기 (로드맵은 요청 때 실시간)")
    parser.add_argument("--job", help="직업 1개만 (예: 인공지능 개발자)")
    parser.add_argument("--graph-only", action="store_true", help="지금 읽은 그래프에 있는 직업만 (시험 그래프로 테스트할 때)")
    parser.add_argument("--sample", type=int, metavar="N", help="그래프에 있는 직업 중 랜덤 N개만 (--graph-only 포함)")
    parser.add_argument("--seed", type=int, help="--sample의 랜덤 시드 (같은 시드 = 같은 직업, 없으면 매번 다름)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_RESULT_DIR,
                        help="직업별 결과 JSON을 저장할 폴더 (기본: backend/output/roadmap)")
    parser.add_argument("--finder", choices=[m.value for m in RetrievalMode],
                        help="[A] 방식 (없으면 app/batch/config.py의 BATCH_CONFIG 값)")
    parser.add_argument("--linker", choices=[m.value for m in RetrievalMode],
                        help="[B] 방식 (없으면 app/batch/config.py의 BATCH_CONFIG 값)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    repo = create_roadmap_repository()               # 서버와 같은 저장소 사용
    jobs = repo.list_jobs()
    if not jobs:
        logger.warning("DB에 직업이 없습니다. 먼저 python -m app.job_import 를 실행하세요")
        return
    if args.job:
        jobs = [j for j in jobs if j.name == args.job]
        if not jobs:
            logger.warning("직업을 찾을 수 없습니다: %s", args.job)
            return
    if args.graph_only or args.sample:
        graph_jobs = {n.id.split(":", 1)[-1] for n in get_graph().nodes.values() if n.type == NodeType.JOB}
        jobs = [j for j in jobs if j.id in graph_jobs]
        logger.info("그래프에 있는 직업만: %d개", len(jobs))
    if args.sample:
        jobs = random.Random(args.seed).sample(jobs, min(args.sample, len(jobs)))
        logger.info("랜덤 %d개 (시드 %s): %s", len(jobs), args.seed, [j.name for j in jobs])

    finder_mode = RetrievalMode(args.finder) if args.finder else BATCH_CONFIG.duty_finder
    linker_mode = RetrievalMode(args.linker) if args.linker else BATCH_CONFIG.duty_linker
    service = build_service(repo, finder_mode=finder_mode, linker_mode=linker_mode,
                            base_data=BaseDataWriter(summarizer=CourseSummarizer()), with_filler=False)
    reports = [service.analyze_job(job) for job in jobs]

    logger.info("=== 전체 결과 ===")
    for r in reports:
        state = "이미 있음" if r.cached else ("완료" if r.done else "일부 실패")
        logger.info("  %s: %s (직무 %d, 새로 분석 %d, 재사용 %d, 실패 %d, 트랙 세트 %d)",
                    r.job, state, len(r.duties), len(r.processed), len(r.reused), len(r.failed), len(r.combos))

    write_result(
        repo, jobs, reports,
        meta={"finder": finder_mode.value, "linker": linker_mode.value, "graph": get_graph().source},
        out_dir=args.out_dir,
    )


if __name__ == "__main__":
    main()
