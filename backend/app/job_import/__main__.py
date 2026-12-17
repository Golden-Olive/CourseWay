"""진입점: python -m app.job_import [--dry-run] [--no-llm] [--refresh-field-descriptions]

분야(job_fields) → 직업(jobs) 순서로 한 트랜잭션에서 적재한다. 실패하면 전부 롤백된다.
"""
import argparse

from .describers import NullFieldDescriber, OpenAIFieldDescriber, ReuseExistingFieldDescriber
from .importers import JobFieldImporter, JobImporter
from .repositories import JobFieldRepository, JobRepository
from .sources import NcsCsvJobCatalogSource


def make_describer_factory(no_llm, refresh):
    def factory(conn):
        existing = {} if refresh else JobFieldRepository(conn).descriptions_by_slug()
        if no_llm:
            inner = NullFieldDescriber()
        else:
            inner = _LazyOpenAI()   # 생성할 분야가 없으면 클라이언트도 만들지 않는다
        return ReuseExistingFieldDescriber(inner, existing)
    return factory


class _LazyOpenAI:
    """실제로 생성할 분야가 있을 때만 OpenAI 클라이언트를 만든다(키가 없어도 재사용만으로 끝나면 통과)."""

    def __init__(self):
        self._impl = None

    def describe(self, fields):
        if not fields:
            return {}
        if self._impl is None:
            self._impl = OpenAIFieldDescriber()
        return self._impl.describe(fields)


def main():
    p = argparse.ArgumentParser(description="NCS CSV → job_fields, jobs 적재")
    p.add_argument("--dry-run", action="store_true", help="CSV 읽기·검증·개수 출력만 (DB, LLM 사용 안 함)")
    p.add_argument("--no-llm", action="store_true", help="분야 설명을 새로 만들지 않음 (DB에 있는 것만 유지)")
    p.add_argument("--refresh-field-descriptions", action="store_true",
                   help="DB에 있는 분야 설명을 무시하고 전부 다시 생성")
    args = p.parse_args()

    source = NcsCsvJobCatalogSource()
    field_importer = JobFieldImporter(source, make_describer_factory(args.no_llm, args.refresh_field_descriptions))
    job_importer = JobImporter(source)

    if args.dry_run:
        print(field_importer.run(dry_run=True))
        print(job_importer.run(dry_run=True))
        return

    from .db import create_engine_from_env
    engine = create_engine_from_env()
    with engine.begin() as conn:
        print(field_importer.run(conn))
        print(job_importer.run(conn))
        print(f"DB 합계: job_fields {JobFieldRepository(conn).count()}, jobs {JobRepository(conn).count()}")


if __name__ == "__main__":
    main()
