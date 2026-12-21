"""진입점: python -m app.program_import [--dry-run] [--csv 경로]

프로그램(programs) → 핵심역량 점수(program_competencies) 순서로 한 트랜잭션에서 적재한다. 실패하면 전부 롤백된다.
"""
import argparse
from pathlib import Path

from app.helpers.config import HSPORTAL_PROGRAMS_CSV

from .importers import ProgramImporter
from .repositories import ProgramCompetencyRepository, ProgramRepository
from .sources import HsportalCsvProgramSource


def main():
    p = argparse.ArgumentParser(description="비교과 포털 CSV → programs, program_competencies 적재")
    p.add_argument("--dry-run", action="store_true", help="CSV 읽기·검증·개수 출력만 (DB 사용 안 함)")
    p.add_argument("--csv", type=Path, default=HSPORTAL_PROGRAMS_CSV, help="읽을 CSV 경로")
    args = p.parse_args()

    importer = ProgramImporter(HsportalCsvProgramSource(args.csv))
    if args.dry_run:
        print(importer.run(dry_run=True))
        return

    from app.job_import.db import create_engine_from_env
    engine = create_engine_from_env()
    with engine.begin() as conn:
        print(importer.run(conn))
        print(f"DB 합계: programs {ProgramRepository(conn).count()}, "
              f"program_competencies {ProgramCompetencyRepository(conn).count()}")


if __name__ == "__main__":
    main()
