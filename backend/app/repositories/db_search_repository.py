"""검색용 DB 저장소 (MySQL, SearchRepository 구현)

읽는 표 (db/schema.sql)
- jobs, job_fields, job_track_matches(1위 트랙 세트 = 추천 트랙), job_duties, ncs_duties, duty_courses
- tracks, courses, course_tracks, curriculum_courses, course_prerequisites
- roadmaps + roadmap_courses (직업 기본 로드맵: user_id가 NULL, job_rank 1)
"""
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from app.repositories.search_repository import CourseDetail, CourseRow, DutyDetail, JobRow, SemesterPick

# 교육과정은 가장 최근 적용 연도만 봄 (연도가 여러 개 쌓여도 섞이지 않게, 연도를 코드에 박지 않음)
LATEST_YEAR = "(SELECT MAX(curriculum_year) FROM curriculum_courses)"

# 한 과목이 여러 트랙에 있을 때 보여 줄 이수구분 우선순위
CATEGORY_ORDER = ["전공필수", "교양필수", "전공선택", "교양선택", "일반선택"]


class DBSearchRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def list_jobs(self) -> list[JobRow]:
        rows = self._all(
            "SELECT j.code, j.name, f.name AS field, j.description "
            "FROM jobs j LEFT JOIN job_fields f ON f.id = j.field_id ORDER BY j.sort_order, j.id"
        )
        return [JobRow(r.code, r.name, r.field, r.description) for r in rows]

    def job_duty_map(self) -> dict[str, list[str]]:
        rows = self._all(
            "SELECT j.code, d.name FROM job_duties jd "
            "JOIN jobs j ON j.id = jd.job_id JOIN ncs_duties d ON d.id = jd.duty_id "
            "ORDER BY j.id, jd.sort_order"
        )
        out: dict[str, list[str]] = {}
        for r in rows:
            out.setdefault(r.code, []).append(r.name)
        return out

    def list_track_names(self) -> list[str]:
        return [r.name for r in self._all("SELECT DISTINCT name FROM tracks ORDER BY name")]

    def list_course_names(self) -> list[str]:
        return [r.name for r in self._all("SELECT DISTINCT name FROM courses ORDER BY name")]

    def job_tracks(self, job_code: str) -> list[str]:
        rows = self._all(
            "SELECT DISTINCT t.name FROM job_track_matches m JOIN jobs j ON j.id = m.job_id "
            "JOIN tracks t ON t.id IN (m.track1_id, m.track2_id) "
            "WHERE j.code = :job AND m.job_rank = 1 ORDER BY t.name",
            job=job_code,                                   # 학과 세트는 track2가 NULL → 1개
        )
        return [r.name for r in rows]

    def job_top_set_reason(self, job_code: str) -> str:
        rows = self._all(
            "SELECT m.track_reason FROM job_track_matches m JOIN jobs j ON j.id = m.job_id "
            "WHERE j.code = :job AND m.job_rank = 1",
            job=job_code,
        )
        return (rows[0].track_reason or "") if rows else ""

    # ------------------------------------------------------------------
    # 직업 기본 로드맵
    #   - 이수구분: 직업 추천 트랙(1위 트랙 세트)에서의 이수구분을 먼저, 없으면 아무 트랙 (CATEGORY_ORDER 순)
    #   - 직업 관련: 직업의 직무(job_duties) → 과목(duty_courses)에 있는 과목
    # ------------------------------------------------------------------
    def job_roadmap(self, job_code: str) -> list[CourseRow]:
        rows = self._all(
            "SELECT c.id, c.code, c.name, c.credits, rc.semester_no "
            "FROM roadmaps r JOIN jobs j ON j.id = r.job_id "
            "JOIN roadmap_courses rc ON rc.roadmap_id = r.id JOIN courses c ON c.id = rc.course_id "
            "WHERE j.code = :job AND r.user_id IS NULL AND r.job_rank = 1 ORDER BY rc.semester_no, c.name",
            job=job_code,
        )
        if not rows:
            return []
        ids = [r.id for r in rows]
        cats = self._all(
            "SELECT ct.course_id, ct.category, (m.job_id IS NOT NULL) AS in_job "
            "FROM course_tracks ct JOIN jobs j ON j.code = :job "
            "LEFT JOIN job_track_matches m ON m.job_id = j.id AND m.job_rank = 1 "
            "AND ct.track_id IN (m.track1_id, m.track2_id) "
            "WHERE ct.course_id IN :ids",
            expanding=("ids",), job=job_code, ids=ids,
        )
        by_course: dict[int, list[tuple[bool, str]]] = {}
        for c in cats:
            by_course.setdefault(c.course_id, []).append((bool(c.in_job), c.category))
        related = {
            r.course_id for r in self._all(
                "SELECT DISTINCT dc.course_id FROM job_duties jd JOIN jobs j ON j.id = jd.job_id "
                "JOIN duty_courses dc ON dc.duty_id = jd.duty_id WHERE j.code = :job",
                job=job_code,
            )
        }
        return [
            CourseRow(r.code, r.name, r.credits, r.semester_no, _pick_category(by_course.get(r.id, [])), r.id in related)
            for r in rows
        ]

    def track_courses(self, track_name: str) -> list[CourseRow]:
        rows = self._all(
            "SELECT c.code, c.name, c.credits, ct.category, MIN(cc.semester_no) AS semester_no "
            "FROM tracks t JOIN course_tracks ct ON ct.track_id = t.id JOIN courses c ON c.id = ct.course_id "
            "LEFT JOIN curriculum_courses cc ON cc.course_id = c.id AND cc.department_id = t.department_id "
            f"AND cc.curriculum_year = {LATEST_YEAR} "
            "WHERE t.name = :track GROUP BY c.id, c.code, c.name, c.credits, ct.category",
            track=track_name,
        )
        out = [CourseRow(r.code, r.name, r.credits, r.semester_no, r.category) for r in rows]
        return sorted(out, key=lambda c: (c.semester_no or 99, c.name))

    # ------------------------------------------------------------------
    # 과목 정보: 이름이 같아도 개설하는 곳(학수번호)마다 학기·트랙·선수 과목·설명이 달라서 학수번호별로 따로 돌려줌
    #   예: 운영체제 V020014(3-1, 선수 컴퓨터구조) / W080020(2-1) / Y030021(3-2)
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # 학기 일반 추천 후보: 최신 교육과정에서 그 학기에 권장된 과목 중 전공 트랙·학과에 있는 것
    #   - 같은 이름이면 하나로 (학부가 다르면 학부마다 한 줄)
    #   - unlocks: 이름이 같은 과목을 선수과목으로 두는 과목 수
    # ------------------------------------------------------------------
    def semester_picks(self, semester_nos: list[int]) -> list[SemesterPick]:
        rows = self._all(
            "SELECT c.name, MAX(c.credits) AS credits, MIN(cc.semester_no) AS semester_no, d.name AS department, "
            "COUNT(DISTINCT ct.track_id) AS tracks, "
            "COUNT(DISTINCT CASE WHEN ct.category = '전공필수' THEN ct.track_id END) AS required, "
            "(SELECT COUNT(DISTINCT p.course_id) FROM course_prerequisites p JOIN courses pc ON pc.id = p.prereq_course_id "
            " WHERE pc.name = c.name) AS unlocks "
            "FROM curriculum_courses cc JOIN courses c ON c.id = cc.course_id JOIN departments d ON d.id = cc.department_id "
            "JOIN course_tracks ct ON ct.course_id = c.id JOIN tracks t ON t.id = ct.track_id AND t.kind IN ('트랙', '학과') "
            f"WHERE cc.curriculum_year = {LATEST_YEAR} AND cc.semester_no IN :nos "
            "GROUP BY c.name, d.name",
            expanding=("nos",), nos=list(semester_nos),
        )
        return [SemesterPick(r.name, r.credits, r.semester_no, r.department, r.tracks, r.required, r.unlocks)
                for r in rows]

    def jobs_with_roadmap(self, limit: int) -> list[str]:
        rows = self._all(
            "SELECT j.name FROM roadmaps r JOIN jobs j ON j.id = r.job_id "
            "WHERE r.user_id IS NULL AND r.job_rank = 1 ORDER BY r.id LIMIT " + str(int(limit))
        )
        return [r.name for r in rows]

    def course_variants(self, course_name: str) -> list[CourseDetail]:
        out = []
        for row in self._all(
            "SELECT id, code, name, credits, description FROM courses WHERE name = :name ORDER BY code",
            name=course_name,
        ):
            semesters = [r.semester_no for r in self._all(
                "SELECT DISTINCT semester_no FROM curriculum_courses "
                f"WHERE course_id = :id AND curriculum_year = {LATEST_YEAR} ORDER BY semester_no", id=row.id)]
            tracks = [(r.name, r.category) for r in self._all(
                "SELECT t.name, ct.category FROM course_tracks ct JOIN tracks t ON t.id = ct.track_id "
                "WHERE ct.course_id = :id ORDER BY t.name", id=row.id)]
            prereqs = [r.name for r in self._all(
                "SELECT DISTINCT p.name FROM course_prerequisites cp JOIN courses p ON p.id = cp.prereq_course_id "
                "WHERE cp.course_id = :id ORDER BY p.name", id=row.id)]
            out.append(CourseDetail(row.code, row.name, row.credits, row.description, semesters, tracks, prereqs))
        return out

    def list_duty_names(self) -> list[str]:
        return [r.name for r in self._all("SELECT DISTINCT name FROM ncs_duties ORDER BY name")]

    # ------------------------------------------------------------------
    # 직무 정보
    #   - 능력단위: DB에 표가 없어서 비워 둠 (검색이 NCS 파일·지식그래프로 채움)
    #   - 관련 과목: duty_courses (배치가 분석한 직무만 있음)
    # ------------------------------------------------------------------
    def duty_detail(self, duty_name: str) -> DutyDetail | None:
        row = self._one(
            "SELECT id, code, name, major_name, middle_name, minor_name FROM ncs_duties "
            "WHERE name = :name ORDER BY id LIMIT 1",
            name=duty_name,
        )
        if row is None:
            return None
        courses = [(r.name, float(r.weight)) for r in self._all(
            "SELECT c.name, MAX(dc.weight) AS weight FROM duty_courses dc JOIN courses c ON c.id = dc.course_id "
            "WHERE dc.duty_id = :id GROUP BY c.name ORDER BY weight DESC, c.name", id=row.id)]
        jobs = [r.name for r in self._all(
            "SELECT DISTINCT j.name FROM job_duties jd JOIN jobs j ON j.id = jd.job_id "
            "WHERE jd.duty_id = :id ORDER BY j.name", id=row.id)]
        path = [p for p in (row.major_name, row.middle_name, row.minor_name) if p]
        return DutyDetail(row.code, row.name, path, [], courses, jobs)

    # ---------------- SQL 실행 도우미 ----------------
    def _all(self, sql: str, expanding: tuple[str, ...] = (), **params):
        stmt = text(sql)
        if expanding:
            stmt = stmt.bindparams(*[bindparam(name, expanding=True) for name in expanding])
        with self._engine.connect() as conn:
            return conn.execute(stmt, params).fetchall()

    def _one(self, sql: str, **params):
        rows = self._all(sql, **params)
        return rows[0] if rows else None


def _pick_category(items: list[tuple[bool, str]]) -> str | None:
    """(추천 트랙인지, 이수구분) 목록 → 보여 줄 이수구분 하나"""
    if not items:
        return None
    pool = [cat for in_job, cat in items if in_job] or [cat for _, cat in items]
    return min(pool, key=lambda c: CATEGORY_ORDER.index(c) if c in CATEGORY_ORDER else len(CATEGORY_ORDER))
