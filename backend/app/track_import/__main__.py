"""진입점: python -m app.track_import [--dry-run] [--csv 경로]

학부(departments) → 트랙(tracks) 순서로 한 트랜잭션에서 적재한다. 실패하면 전부 롤백된다.
"""
import argparse
from pathlib import Path

from app.helpers.config import DEPTS_TRACKS_CSV

from .importers import TrackImporter
from .repositories import DepartmentRepository, TrackRepository
from .sources import DeptsTracksCsvSource


def main():
    p = argparse.ArgumentParser(description="학부·트랙 CSV → departments, tracks 적재")
    p.add_argument("--dry-run", action="store_true", help="CSV 읽기·검증·개수 출력만 (DB 사용 안 함)")
    p.add_argument("--csv", type=Path, default=DEPTS_TRACKS_CSV, help="읽을 CSV 경로")
    args = p.parse_args()

    importer = TrackImporter(DeptsTracksCsvSource(args.csv))
    if args.dry_run:
        print(importer.run(dry_run=True))
        return

    from app.job_import.db import create_engine_from_env
    engine = create_engine_from_env()
    with engine.begin() as conn:
        print(importer.run(conn))
        print(f"DB 합계: departments {DepartmentRepository(conn).count()}, tracks {TrackRepository(conn).count()}")


if __name__ == "__main__":
    main()
