"""Repository: job_fields, jobs 테이블에 대한 SQL은 여기서만 다룬다.

upsert는 UNIQUE 키(job_fields.slug, jobs.code) 기준 INSERT ... ON DUPLICATE KEY UPDATE.
id가 바뀌지 않으므로 users, roadmaps 등이 거는 FK가 깨지지 않는다.
description은 COALESCE로 갱신해, 새 값이 NULL이면 기존 설명을 지우지 않는다.
(MySQL 8.0.16 호환을 위해 VALUES() 문법 사용)
"""
from sqlalchemy import text

from .records import JobFieldRecord


class JobFieldRepository:
    UPSERT = text("""
        INSERT INTO job_fields (slug, name, description, sort_order)
        VALUES (:slug, :name, :description, :sort_order)
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            description = COALESCE(VALUES(description), description),
            sort_order = VALUES(sort_order)
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, records: list[JobFieldRecord]):
        if records:
            self.conn.execute(self.UPSERT, [
                {"slug": r.slug, "name": r.name, "description": r.description, "sort_order": r.sort_order}
                for r in records])

    def ids_by_slug(self) -> dict[str, int]:
        return {slug: id_ for id_, slug in self.conn.execute(text("SELECT id, slug FROM job_fields"))}

    def descriptions_by_slug(self) -> dict[str, tuple[str, str | None]]:
        rows = self.conn.execute(text("SELECT slug, name, description FROM job_fields"))
        return {slug: (name, desc) for slug, name, desc in rows}

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM job_fields")).scalar_one()


class JobRepository:
    UPSERT = text("""
        INSERT INTO jobs (code, field_id, slug, name, description, sort_order)
        VALUES (:code, :field_id, :slug, :name, :description, :sort_order)
        ON DUPLICATE KEY UPDATE
            field_id = VALUES(field_id),
            slug = VALUES(slug),
            name = VALUES(name),
            description = COALESCE(VALUES(description), description),
            sort_order = VALUES(sort_order)
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, rows: list[dict]):
        """rows: code, field_id, slug, name, description, sort_order 키를 가진 dict 목록."""
        if rows:
            self.conn.execute(self.UPSERT, rows)

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM jobs")).scalar_one()
