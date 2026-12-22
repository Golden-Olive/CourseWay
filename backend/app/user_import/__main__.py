"""진입점: python -m app.user_import [--dry-run] [--students 경로] [--job-analysis 경로] [--reset-password]

학생·직무분석을 한 트랜잭션에서 적재한다. 실패하면 전부 롤백된다.
- 새 사용자의 비밀번호는 데모 공통 비밀번호(DEMO_STUDENT_PASSWORD)를 해시로 저장
- 이미 있는 사용자의 비밀번호는 --reset-password를 줄 때만 바꿈
- 비밀번호를 바꾸려면 --password-env 환경변수 이름을 줌 (명령줄에 비밀번호를 직접 쓰지 않도록)
"""
import argparse
import os
from pathlib import Path

from app.helpers.config import DEMO_STUDENT_PASSWORD, JOB_ANALYSIS_JSON, STUDENTS_JSON

from .importers import UserImporter
from .repositories import UserRepository
from .sources import FakeUserJsonSource


def main():
    p = argparse.ArgumentParser(description="가상 학생·직무분석 JSON → users 및 user_* 표 적재")
    p.add_argument("--dry-run", action="store_true", help="JSON 읽기·검증·개수 출력만 (DB 사용 안 함)")
    p.add_argument("--students", type=Path, default=STUDENTS_JSON, help="학생 JSON 경로")
    p.add_argument("--job-analysis", type=Path, default=JOB_ANALYSIS_JSON, help="직무분석 JSON 경로")
    p.add_argument("--password-env", metavar="NAME", help="초기 비밀번호를 읽을 환경변수 이름 (기본: 데모 공통 비밀번호)")
    p.add_argument("--reset-password", action="store_true", help="이미 있는 사용자의 비밀번호도 초기 비밀번호로 바꿈")
    args = p.parse_args()

    password = DEMO_STUDENT_PASSWORD
    if args.password_env:
        password = os.environ.get(args.password_env, "")
        if not password:
            p.error(f"환경변수 {args.password_env}가 비어 있음")

    importer = UserImporter(FakeUserJsonSource(args.students, args.job_analysis),
                            password=password, reset_password=args.reset_password)
    if args.dry_run:
        print(importer.run(dry_run=True))
        return

    from app.job_import.db import create_engine_from_env
    engine = create_engine_from_env()
    with engine.begin() as conn:
        print(importer.run(conn))
        print(f"DB 합계: users {UserRepository(conn).count()}")


if __name__ == "__main__":
    main()
