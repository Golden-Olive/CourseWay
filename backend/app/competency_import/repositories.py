"""Repository: ncs_competency_areas, ncs_competencies, ncs_competency_elements 테이블에 대한 SQL은 여기서만 다룬다.

모두 코드(code) 기준 INSERT ... ON DUPLICATE KEY UPDATE. 넘겨받지 않은 행은 건드리지 않는다.
(MySQL 8.0.16 호환을 위해 VALUES() 문법 사용)
"""
from sqlalchemy import text


class _CodeTableRepository:
    table = ""
    columns: tuple[str, ...] = ()   # code 포함, id 제외

    def __init__(self, conn):
        self.conn = conn

    def _upsert_sql(self):
        cols = self.columns
        return text(f"""
            INSERT INTO {self.table} ({", ".join(cols)})
            VALUES ({", ".join(f":{c}" for c in cols)})
            ON DUPLICATE KEY UPDATE
                {", ".join(f"{c} = VALUES({c})" for c in cols if c != "code")}
        """)

    def upsert_many(self, rows: list[dict]):
        if rows:
            self.conn.execute(self._upsert_sql(), rows)

    def ids_by_code(self) -> dict[str, int]:
        return {r.code: r.id for r in self.conn.execute(text(f"SELECT id, code FROM {self.table}"))}

    def count(self) -> int:
        return self.conn.execute(text(f"SELECT COUNT(*) FROM {self.table}")).scalar_one()


class AreaRepository(_CodeTableRepository):
    table = "ncs_competency_areas"
    columns = ("code", "name")


class CompetencyRepository(_CodeTableRepository):
    table = "ncs_competencies"
    columns = ("code", "area_id", "name", "description")


class ElementRepository(_CodeTableRepository):
    table = "ncs_competency_elements"
    columns = ("code", "competency_id", "name")
