"""진입점: python -m app.competency_import [--dry-run] [--csv 경로]

영역 → 하위능력 → 요소 순서로 한 트랜잭션에서 적재한다. 실패하면 전부 롤백된다.
"""
import argparse
from pathlib import Path

from app.helpers.config import NCS_COMMON_COMPETENCY_CSV

from .importers import CompetencyImporter
from .repositories import AreaRepository, CompetencyRepository, ElementRepository
from .sources import NcsCommonCompetencyCsvSource


def main():
    p = argparse.ArgumentParser(
        description="NCS 직무 공통 능력 CSV → ncs_competency_areas, ncs_competencies, ncs_competency_elements 적재")
    p.add_argument("--dry-run", action="store_true", help="CSV 읽기·검증·개수 출력만 (DB 사용 안 함)")
    p.add_argument("--csv", type=Path, default=NCS_COMMON_COMPETENCY_CSV, help="읽을 CSV 경로")
    args = p.parse_args()

    importer = CompetencyImporter(NcsCommonCompetencyCsvSource(args.csv))
    if args.dry_run:
        print(importer.run(dry_run=True))
        return

    from app.job_import.db import create_engine_from_env
    engine = create_engine_from_env()
    with engine.begin() as conn:
        print(importer.run(conn))
        print(f"DB 합계: ncs_competency_areas {AreaRepository(conn).count()}, "
              f"ncs_competencies {CompetencyRepository(conn).count()}, "
              f"ncs_competency_elements {ElementRepository(conn).count()}")


if __name__ == "__main__":
    main()
