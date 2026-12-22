"""Repository: courses, course_tracks, course_sections 테이블에 대한 SQL은 여기서만 다룬다.

- courses: code 기준 upsert. description은 COALESCE로 기존 값을 지키고(배치 base_data가 넣은 요약을 덮지 않음) 비어 있을 때만 채운다
- course_tracks: (course_id, track_id) 기준 upsert, category만 갱신
- course_sections: plan_key 기준 upsert, 모든 칼럼 갱신
넘겨받지 않은 행은 건드리지 않는다. (MySQL 8.0.16 호환을 위해 VALUES() 문법 사용)
"""
from sqlalchemy import text

SECTION_COLUMNS = (
    "course_id", "plan_key", "semester", "section", "name", "credit_type", "target_year", "time_room",
    "professor", "department", "overview", "goal", "prerequisite", "textbook", "reference",
    "grade_attendance", "grade_midterm", "grade_final", "grade_assignment", "grade_presentation", "grade_attitude",
    "uses_ai", "pbl", "english_class", "capstone", "outcomes", "weeks",
)


class CourseRepository:
    UPSERT = text("""
        INSERT INTO courses (code, name, credits, department_id, description)
        VALUES (:code, :name, :credits, :department_id, :description)
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            credits = VALUES(credits),
            department_id = VALUES(department_id),
            description = COALESCE(description, VALUES(description))
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, rows: list[dict]):
        if rows:
            self.conn.execute(self.UPSERT, rows)

    def ids_by_code(self) -> dict[str, int]:
        return {r.code: r.id for r in self.conn.execute(text("SELECT id, code FROM courses"))}

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM courses")).scalar_one()


class CourseTrackRepository:
    UPSERT = text("""
        INSERT INTO course_tracks (course_id, track_id, category)
        VALUES (:course_id, :track_id, :category)
        ON DUPLICATE KEY UPDATE category = VALUES(category)
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, rows: list[dict]):
        if rows:
            self.conn.execute(self.UPSERT, rows)

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM course_tracks")).scalar_one()


class CourseSectionRepository:
    UPSERT = text(f"""
        INSERT INTO course_sections ({", ".join(SECTION_COLUMNS)})
        VALUES ({", ".join(f":{c}" for c in SECTION_COLUMNS)})
        ON DUPLICATE KEY UPDATE
            {", ".join(f"{c} = VALUES({c})" for c in SECTION_COLUMNS if c != "plan_key")}
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, rows: list[dict]):
        """rows: SECTION_COLUMNS 키를 가진 dict 목록 (outcomes·weeks는 JSON 문자열)."""
        if rows:
            self.conn.execute(self.UPSERT, rows)

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM course_sections")).scalar_one()
