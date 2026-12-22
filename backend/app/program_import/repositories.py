"""Repository: programs, program_competencies 테이블에 대한 SQL은 여기서만 다룬다.

programs는 포털 번호(id) 기준 INSERT ... ON DUPLICATE KEY UPDATE. 넘겨받지 않은 프로그램은 건드리지 않는다.
(MySQL 8.0.16 호환을 위해 VALUES() 문법 사용)
"""
from dataclasses import fields

from sqlalchemy import text

from .records import ProgramRecord

PROGRAM_COLUMNS = [f.name for f in fields(ProgramRecord) if f.name != "competencies"]


class ProgramRepository:
    UPSERT = text(f"""
        INSERT INTO programs ({", ".join(PROGRAM_COLUMNS)})
        VALUES ({", ".join(f":{c}" for c in PROGRAM_COLUMNS)})
        ON DUPLICATE KEY UPDATE
            {", ".join(f"{c} = VALUES({c})" for c in PROGRAM_COLUMNS if c != "id")}
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, records: list[ProgramRecord]):
        if records:
            self.conn.execute(self.UPSERT, [{c: getattr(r, c) for c in PROGRAM_COLUMNS} for r in records])

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM programs")).scalar_one()


class ProgramCompetencyRepository:
    DELETE = text("DELETE FROM program_competencies WHERE program_id = :program_id")
    INSERT = text("""
        INSERT INTO program_competencies (program_id, competency, score)
        VALUES (:program_id, :competency, :score)
    """)

    def __init__(self, conn):
        self.conn = conn

    def replace_many(self, records: list[ProgramRecord]):
        """넘겨받은 프로그램의 역량 점수를 지우고 다시 넣는다(원본에서 빠진 역량이 남지 않게)."""
        if records:
            self.conn.execute(self.DELETE, [{"program_id": r.id} for r in records])
        rows = [{"program_id": r.id, "competency": name, "score": score}
                for r in records for name, score in r.competencies]
        if rows:
            self.conn.execute(self.INSERT, rows)

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM program_competencies")).scalar_one()
