"""Repository: ncs_duties 테이블에 대한 SQL은 여기서만 다룬다.

code 기준 INSERT ... ON DUPLICATE KEY UPDATE. id가 바뀌지 않으므로 job_duties·duty_courses의 FK가 깨지지 않는다.
description은 넣지 않으므로 기존 값이 그대로 남는다. (MySQL 8.0.16 호환을 위해 VALUES() 문법 사용)
"""
from sqlalchemy import text


class DutyRepository:
    UPSERT = text("""
        INSERT INTO ncs_duties (code, name, major_name, middle_name, minor_name)
        VALUES (:code, :name, :major_name, :middle_name, :minor_name)
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            major_name = VALUES(major_name),
            middle_name = VALUES(middle_name),
            minor_name = VALUES(minor_name)
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, rows: list[dict]):
        if rows:
            self.conn.execute(self.UPSERT, rows)

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM ncs_duties")).scalar_one()
