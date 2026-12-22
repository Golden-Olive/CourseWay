"""Repository: departments, tracks 테이블에 대한 SQL은 여기서만 다룬다.

- departments: name 기준 INSERT IGNORE (이름 말고 다른 칼럼이 없음)
- tracks: code 기준 INSERT ... ON DUPLICATE KEY UPDATE → 학부·이름이 바뀌어도 같은 행(id)이 갱신된다
  (base_data가 넣는 임시학과 트랙은 code가 NULL이라 건드리지 않는다)
(MySQL 8.0.16 호환을 위해 VALUES() 문법 사용)
"""
from sqlalchemy import text


class DepartmentRepository:
    def __init__(self, conn):
        self.conn = conn

    def insert_missing(self, names: list[str]):
        if names:
            self.conn.execute(text("INSERT IGNORE INTO departments (name) VALUES (:name)"),
                              [{"name": n} for n in names])

    def ids_by_name(self) -> dict[str, int]:
        return {r.name: r.id for r in self.conn.execute(text("SELECT id, name FROM departments"))}

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM departments")).scalar_one()


class TrackRepository:
    UPSERT = text("""
        INSERT INTO tracks (code, department_id, name, kind)
        VALUES (:code, :department_id, :name, :kind)
        ON DUPLICATE KEY UPDATE
            department_id = VALUES(department_id),
            name = VALUES(name),
            kind = VALUES(kind)
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, rows: list[dict]):
        """rows: code, department_id, name, kind 키를 가진 dict 목록."""
        if rows:
            self.conn.execute(self.UPSERT, rows)

    def ids_by_code(self) -> dict[str, int]:
        rows = self.conn.execute(text("SELECT id, code FROM tracks WHERE code IS NOT NULL"))
        return {r.code: r.id for r in rows}

    def departments_by_code(self) -> dict[str, tuple[int, str]]:
        """트랙 코드 → (학부 id, kind)."""
        rows = self.conn.execute(text("SELECT code, department_id, kind FROM tracks WHERE code IS NOT NULL"))
        return {r.code: (r.department_id, r.kind) for r in rows}

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM tracks")).scalar_one()
