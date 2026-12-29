"""Repository: 사용자 관련 표에 대한 SQL은 여기서만 다룬다.

- users: login_id 기준 INSERT ... ON DUPLICATE KEY UPDATE → id가 그대로라 로드맵 등 FK가 안 깨짐
  · password_hash는 새 사용자에게만 넣고, 이미 있으면 reset_password()로만 바꿈
- 자식 표(user_tracks, 이수 과목, 자격증, 비교과, 직무분석)는 그 사용자 행을 지우고 다시 넣음 → 여러 번 실행해도 같은 결과
- companies: code 기준 upsert (공개 정보)
(MySQL 8.0.16 호환을 위해 VALUES() 문법 사용)
"""
import json

from sqlalchemy import bindparam, text


class LookupRepository:
    """다른 적재 모듈이 넣어 둔 표에서 코드 → id 찾기 (읽기 전용)"""

    def __init__(self, conn):
        self.conn = conn

    def tracks_by_code(self) -> dict[str, tuple[int, int]]:
        """트랙 코드 → (트랙 id, 학부 id)"""
        rows = self.conn.execute(text("SELECT id, code, department_id FROM tracks WHERE code IS NOT NULL"))
        return {r.code: (r.id, r.department_id) for r in rows}

    def course_ids(self, codes: list[str]) -> dict[str, int]:
        if not codes:
            return {}
        stmt = text("SELECT id, code FROM courses WHERE code IN :codes").bindparams(bindparam("codes", expanding=True))
        return {r.code: r.id for r in self.conn.execute(stmt, {"codes": sorted(set(codes))})}

    def program_ids(self, titles: list[str]) -> dict[str, int]:
        """제목이 정확히 같은 프로그램이 1개일 때만 연결 (여러 개면 어느 것인지 몰라 연결 안 함)"""
        if not titles:
            return {}
        stmt = text("SELECT title, MIN(id) AS id, COUNT(*) AS n FROM programs WHERE title IN :titles GROUP BY title"
                    ).bindparams(bindparam("titles", expanding=True))
        return {r.title: r.id for r in self.conn.execute(stmt, {"titles": sorted(set(titles))}) if r.n == 1}

    def existing_program_ids(self, ids: list[int]) -> set[int]:
        """programs에 실제로 있는 id만 돌려준다 (programId로 적힌 이수 내역 연결용)"""
        if not ids:
            return set()
        stmt = text("SELECT id FROM programs WHERE id IN :ids").bindparams(bindparam("ids", expanding=True))
        return {r.id for r in self.conn.execute(stmt, {"ids": sorted(set(ids))})}


class UserRepository:
    UPSERT = text("""
        INSERT INTO users (login_id, password_hash, name, department_id, college, enrollment_status,
                           admission_year, cumulative_gpa, completed_semesters, current_semester_no)
        VALUES (:login_id, :password_hash, :name, :department_id, :college, :enrollment_status,
                :admission_year, :cumulative_gpa, :completed_semesters, :current_semester_no)
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            department_id = VALUES(department_id),
            college = VALUES(college),
            enrollment_status = VALUES(enrollment_status),
            admission_year = VALUES(admission_year),
            cumulative_gpa = VALUES(cumulative_gpa),
            completed_semesters = VALUES(completed_semesters),
            current_semester_no = VALUES(current_semester_no)
    """)

    def __init__(self, conn):
        self.conn = conn

    def existing_login_ids(self, login_ids: list[str]) -> set[str]:
        if not login_ids:
            return set()
        stmt = text("SELECT login_id FROM users WHERE login_id IN :ids").bindparams(bindparam("ids", expanding=True))
        return {r.login_id for r in self.conn.execute(stmt, {"ids": login_ids})}

    def upsert(self, row: dict) -> int:
        self.conn.execute(self.UPSERT, row)
        return self.conn.execute(text("SELECT id FROM users WHERE login_id = :id"), {"id": row["login_id"]}).scalar_one()

    def reset_password(self, user_id: int, password_hash: str):
        self.conn.execute(text("UPDATE users SET password_hash = :h WHERE id = :id"), {"h": password_hash, "id": user_id})

    def count(self) -> int:
        return self.conn.execute(text("SELECT COUNT(*) FROM users")).scalar_one()


class UserDetailRepository:
    """한 사용자의 자식 표를 통째로 바꿔 쓰기"""

    CHILD_TABLES = ("user_tracks", "user_completed_courses", "user_certificates", "user_programs")

    def __init__(self, conn):
        self.conn = conn

    def _replace(self, table: str, user_id: int, sql: str, rows: list[dict]):
        self.conn.execute(text(f"DELETE FROM {table} WHERE user_id = :uid"), {"uid": user_id})
        if rows:
            self.conn.execute(text(sql), rows)

    def replace_tracks(self, user_id: int, rows: list[dict]):
        self._replace("user_tracks", user_id,
                      "INSERT INTO user_tracks (user_id, track_id, priority) VALUES (:user_id, :track_id, :priority)", rows)

    def replace_courses(self, user_id: int, rows: list[dict]):
        self._replace("user_completed_courses", user_id, """
            INSERT INTO user_completed_courses
                (user_id, course_id, course_code, course_name, credits, category, semester_no, taken_year, taken_term,
                 grade, grade_point, in_progress, sort_order, source, imported_at)
            VALUES (:user_id, :course_id, :course_code, :course_name, :credits, :category, :semester_no, :taken_year,
                    :taken_term, :grade, :grade_point, :in_progress, :sort_order, 'import', UTC_TIMESTAMP())
        """, rows)

    def replace_certificates(self, user_id: int, rows: list[dict]):
        self._replace("user_certificates", user_id, """
            INSERT INTO user_certificates (user_id, sort_order, name, issuer, acquired_label)
            VALUES (:user_id, :sort_order, :name, :issuer, :acquired_label)
        """, rows)

    def replace_programs(self, user_id: int, rows: list[dict]):
        self._replace("user_programs", user_id, """
            INSERT INTO user_programs (user_id, sort_order, program_id, name, points, period_start, period_end, completed)
            VALUES (:user_id, :sort_order, :program_id, :name, :points, :period_start, :period_end, :completed)
        """, rows)


class CompanyRepository:
    UPSERT = text("""
        INSERT INTO companies (code, name, industry, website, description)
        VALUES (:code, :name, :industry, :website, :description)
        ON DUPLICATE KEY UPDATE
            name = VALUES(name), industry = VALUES(industry), website = VALUES(website), description = VALUES(description)
    """)

    def __init__(self, conn):
        self.conn = conn

    def upsert_many(self, rows: list[dict]) -> dict[str, int]:
        if rows:
            self.conn.execute(self.UPSERT, rows)
        return {r.code: r.id for r in self.conn.execute(text("SELECT id, code FROM companies"))}


class JobAnalysisRepository:
    """한 사용자의 직무분석을 통째로 바꿔 쓰기 (근거 과목·요구 수준·추천 과목은 FK CASCADE로 같이 지워짐)"""

    def __init__(self, conn):
        self.conn = conn

    def delete(self, user_id: int):
        for table in ("user_company_matches", "user_common_competencies", "user_competencies", "user_job_analyses"):
            self.conn.execute(text(f"DELETE FROM {table} WHERE user_id = :uid"), {"uid": user_id})

    def insert_summary(self, row: dict):
        self.conn.execute(text("INSERT INTO user_job_analyses (user_id, status_label, summary) "
                               "VALUES (:user_id, :status_label, :summary)"), row)

    def insert_competencies(self, competencies: list[dict], evidence: list[dict]):
        if competencies:
            self.conn.execute(text("""
                INSERT INTO user_competencies (user_id, ncs_code, name, level, grid_row, grid_col, sort_order)
                VALUES (:user_id, :ncs_code, :name, :level, :grid_row, :grid_col, :sort_order)
            """), competencies)
        if evidence:
            self.conn.execute(text("""
                INSERT INTO user_competency_courses (user_id, ncs_code, course_code, course_id, sort_order)
                VALUES (:user_id, :ncs_code, :course_code, :course_id, :sort_order)
            """), evidence)

    def insert_common_competencies(self, rows: list[dict]):
        if rows:
            self.conn.execute(text("""
                INSERT INTO user_common_competencies (user_id, competency_key, name, level, evidence, sort_order)
                VALUES (:user_id, :competency_key, :name, :level, :evidence, :sort_order)
            """), rows)

    def insert_match(self, row: dict) -> int:
        row = {**row, "certificates": json.dumps(row["certificates"], ensure_ascii=False),
               "next_steps": json.dumps(row["next_steps"], ensure_ascii=False)}
        result = self.conn.execute(text("""
            INSERT INTO user_company_matches (user_id, company_id, role, pick, advice, certificates, next_steps, sort_order)
            VALUES (:user_id, :company_id, :role, :pick, :advice, :certificates, :next_steps, :sort_order)
        """), row)
        return result.lastrowid

    def insert_match_details(self, requirements: list[dict], courses: list[dict]):
        if requirements:
            self.conn.execute(text("""
                INSERT INTO user_company_requirements (match_id, competency_key, required, sort_order)
                VALUES (:match_id, :competency_key, :required, :sort_order)
            """), requirements)
        if courses:
            self.conn.execute(text("""
                INSERT INTO user_company_courses (match_id, course_code, course_id, course_name, semester_no, sort_order)
                VALUES (:match_id, :course_code, :course_id, :course_name, :semester_no, :sort_order)
            """), courses)
