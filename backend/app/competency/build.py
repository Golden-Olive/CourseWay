"""사전 저장 (data_pipeline의 competency 단계): 비교과 ↔ 직업공통능력, 직업 ↔ 직업공통능력

- 이미 저장된 프로그램·직업은 건너뜀 (--redo면 직업은 다시)
- 안 돌려도 됨: 비교과 추천 API가 요청 때 필요한 것만 계산함
- 먼저 필요한 데이터: 직업(job_import), 직업공통능력(competency_import), 비교과(program_import)

backend 폴더에서 실행:
    python -m app.competency.build                     # 비교과 매칭 + 직업 전부
    python -m app.competency.build --programs          # 비교과 매칭만
    python -m app.competency.build --jobs              # 직업만
    python -m app.competency.build --job "SW 개발자"   # 비교과 매칭 + 직업 1개만
    python -m app.competency.build --jobs --redo       # 직업 점수를 다시 계산
"""
import argparse
import logging
import sys
import time

from app.repositories.roadmap_repository import create_db_engine, create_roadmap_repository

from .factory import build_extracurricular_service


def main() -> None:
    p = argparse.ArgumentParser(description="비교과 ↔ 직업공통능력, 직업 ↔ 직업공통능력 사전 저장")
    p.add_argument("--programs", action="store_true", help="비교과 매칭만")
    p.add_argument("--jobs", action="store_true", help="직업 점수만")
    p.add_argument("--job", help="직업은 이 1개만 (이름)")
    p.add_argument("--redo", action="store_true", help="저장된 직업 점수도 다시 계산")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    service = build_extracurricular_service(create_db_engine())
    do_programs = not args.jobs
    do_jobs = not args.programs
    start = time.time()

    if do_programs:
        n = service.ensure_programs()
        print(f"[비교과 매칭] 새로 매칭 {n}개")

    if do_jobs:
        repo = create_roadmap_repository()
        jobs = repo.list_jobs()
        if args.job:
            jobs = [j for j in jobs if j.name == args.job]
            if not jobs:
                print(f"없는 직업입니다: {args.job}")
                sys.exit(1)
        failed = []
        for i, job in enumerate(jobs, 1):
            scores = service.ensure_job(job, redo=args.redo)
            if not scores:
                failed.append(job.name)
            print(f"[직업공통능력] {i}/{len(jobs)} {job.name}: {'실패' if not scores else f'{len(scores)}개'}", flush=True)
        print(f"[직업공통능력] 직업 {len(jobs)}개, 실패 {len(failed)}개 {failed[:10]}")

    print(f"끝 ({time.time() - start:.0f}초)")


if __name__ == "__main__":
    main()
