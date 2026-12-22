"""진입점: python -m app.course_import [--dry-run] [--json 경로]

과목(courses) → 소속 트랙(course_tracks) → 분반 계획서(course_sections) 순서로 한 트랜잭션에서 적재한다.
실패하면 전부 롤백된다. 트랙(app.track_import)이 먼저 들어가 있어야 한다.
"""
import argparse
from pathlib import Path

from app.helpers.config import COURSES_JSON

from .importers import CourseImporter
from .repositories import CourseRepository, CourseSectionRepository, CourseTrackRepository
from .sources import CoursesJsonSource


def main():
    p = argparse.ArgumentParser(description="courses.json → courses, course_tracks, course_sections 적재")
    p.add_argument("--dry-run", action="store_true", help="파일 읽기·검증·개수 출력만 (DB 사용 안 함)")
    p.add_argument("--json", type=Path, default=COURSES_JSON, help="읽을 과목 JSON 경로")
    args = p.parse_args()

    importer = CourseImporter(CoursesJsonSource(args.json))
    if args.dry_run:
        print(importer.run(dry_run=True))
        return

    from app.job_import.db import create_engine_from_env
    engine = create_engine_from_env()
    with engine.begin() as conn:
        print(importer.run(conn))
        print(f"DB 합계: courses {CourseRepository(conn).count()}, "
              f"course_tracks {CourseTrackRepository(conn).count()}, "
              f"course_sections {CourseSectionRepository(conn).count()}")


if __name__ == "__main__":
    main()
