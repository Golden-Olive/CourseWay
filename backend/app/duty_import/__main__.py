"""진입점: python -m app.duty_import [--dry-run] [--csv 경로 ...]

NCS 세분류를 ncs_duties에 한 트랜잭션으로 적재한다. 실패하면 전부 롤백된다.
"""
import argparse
from pathlib import Path

from app.helpers.config import NCS_CLPOS_CSV, NCS_KSA_CSV

from .importers import DutyImporter
from .repositories import DutyRepository
from .sources import NcsDutyCsvSource


def main():
    p = argparse.ArgumentParser(description="NCS CSV → ncs_duties 적재")
    p.add_argument("--dry-run", action="store_true", help="CSV 읽기·검증·개수 출력만 (DB 사용 안 함)")
    p.add_argument("--csv", type=Path, nargs="+", default=[NCS_CLPOS_CSV, NCS_KSA_CSV],
                   help="읽을 NCS CSV 경로들 (기본: ncs_clpos_unit.csv, ncs_ksa_ability_attitude.csv)")
    args = p.parse_args()

    importer = DutyImporter(NcsDutyCsvSource(args.csv))
    if args.dry_run:
        print(importer.run(dry_run=True))
        return

    from app.job_import.db import create_engine_from_env
    engine = create_engine_from_env()
    with engine.begin() as conn:
        print(importer.run(conn))
        print(f"DB 합계: ncs_duties {DutyRepository(conn).count()}")


if __name__ == "__main__":
    main()
