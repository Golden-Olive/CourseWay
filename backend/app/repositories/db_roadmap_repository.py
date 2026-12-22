"""DB 저장소 (MySQL, RoadmapRepository 구현)

DB 표 (db/schema.sql)
- 읽기: jobs, courses, curriculum_courses(학기), course_tracks(필수 여부), ncs_duties, job_duties, duty_courses,
        roadmaps + roadmap_courses, job_track_matches + tracks(추천 트랙 세트)
- 쓰기: job_duties(직업 → 직무), duty_courses(직무 → 과목),
        roadmaps + roadmap_courses(직업 로드맵: 과목 + 학기, 트랙 세트 순위 job_rank마다 1개, 기본 = 1위)
* job_track_matches(트랙 세트 + 이유 + 근거)는 트랙 세트 저장소(DBTrackComboStore)가 씀

코드 ↔ DB 연결 (그래프 키 = DB code 칼럼)
- Job.id    = jobs.code        (그래프 job_id, 예: NJ1904)
- Duty.id   = ncs_duties.code  (세분류 코드, 예: 20010705)
- Course.id = courses.code     (학수번호, 예: M020044)
DB 안의 정수 id는 이 파일 안에서만 씀 (바깥 코드는 모름)

분석했나? 판단 (칼럼 추가 없이 조회로)
- 직업: 트랙 조합(job_track_matches의 직업 쪽 행, job_rank 있음)이 있으면 분석 끝남
  (job_duties는 직무를 찾자마자 저장하므로 '끝남' 표시로 못 씀, 조합은 모든 직무를 끝낸 뒤에만 저장함)
  * 로드맵은 요청 때 만들어서 분석 끝남 표시로 못 씀. 예전 조립(조합 없음)용으로 기본 로드맵이 있어도 끝남
- 직무: duty_courses에 행이 있으면 분석 끝남 (관련 과목 0개면 다음에 다시 분석)
"""
import logging

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from app.domain.models import Course, Duty, DutyCourseLink, Job, JobField, RoadmapCourse

logger = logging.getLogger(__name__)

SEMESTERS = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]   # semester_no 1~8 순서


class DBRoadmapRepository:
    # ==================================================================
    # engine: SQLAlchemy 엔진 (MySQL 접속)
    #   - 그래프 파일은 읽지 않음 (서비스는 DB만 기준으로 함)
    # ==================================================================
    def __init__(self, engine: Engine):
        self._engine = engine

    # ---------------- 읽기 ----------------
    def find_job(self, name: str) -> Job | None:
        row = self._one("SELECT code, name FROM jobs WHERE name = :name ORDER BY id LIMIT 1", name=name)
        return Job(id=row.code, name=row.name) if row else None

    def list_jobs(self) -> list[Job]:
        rows = self._all("SELECT code, name FROM jobs ORDER BY sort_order, id")
        return [Job(id=r.code, name=r.name) for r in rows]

    # ------------------------------------------------------------------
    # 분야 + 분야별 직업 (직업 선택 화면)
    #   - 분야: job_fields.sort_order 순, 직업: jobs.sort_order 순
    # ------------------------------------------------------------------
    def list_fields(self) -> list[JobField]:
        fields = self._all("SELECT id, slug, name, description FROM job_fields ORDER BY sort_order, id")
        jobs = self._all("SELECT field_id, code, name FROM jobs ORDER BY sort_order, id")
        by_field: dict[int, list[Job]] = {}
        for r in jobs:
            by_field.setdefault(r.field_id, []).append(Job(id=r.code, name=r.name))
        return [
            JobField(id=f.id, slug=f.slug, name=f.name, description=f.description, jobs=tuple(by_field.get(f.id, [])))
            for f in fields
        ]

    # ------------------------------------------------------------------
    # 과목 + 학기
    #   - 학기: curriculum_courses.semester_no (1 → 1-1, 2 → 1-2, 3 → 2-1 ... 8 → 4-2)
    #   - 한 과목이 교육과정에 여러 번 있으면 가장 이른 학기
    #   - 교육과정에 없는 과목(학년 없음)은 학기 "" 로 돌려줌
    #   - 필수: course_tracks.category가 전공필수·교양필수인 트랙이 하나라도 있으면 True
    # ------------------------------------------------------------------
    def list_courses(self, semester: str | None = None) -> list[Course]:
        rows = self._all(
            "SELECT c.code, c.name, c.credits, MIN(cc.semester_no) AS semester_no, "
            "MAX(ct.category IN ('전공필수', '교양필수')) AS required "
            "FROM courses c LEFT JOIN curriculum_courses cc ON cc.course_id = c.id "
            "LEFT JOIN course_tracks ct ON ct.course_id = c.id "
            "GROUP BY c.id, c.code, c.name, c.credits"
        )
        courses = [
            Course(
                id=r.code,
                name=r.name,
                semester=SEMESTERS[r.semester_no - 1] if r.semester_no else "",
                credit=r.credits,
                required=bool(r.required),
            )
            for r in rows
        ]
        return [c for c in courses if semester is None or c.semester == semester]

    def list_job_duties(self, job_id: str) -> list[Duty]:
        rows = self._all(
            "SELECT d.code, d.name, jd.relevance_score FROM job_duties jd "
            "JOIN jobs j ON j.id = jd.job_id JOIN ncs_duties d ON d.id = jd.duty_id "
            "WHERE j.code = :code ORDER BY jd.sort_order, d.code",
            code=job_id,
        )
        return [
            Duty(id=r.code, name=r.name, relevance=float(r.relevance_score) if r.relevance_score is not None else None)
            for r in rows
        ]

    def get_duties(self, duty_ids: list[str]) -> list[Duty]:
        if not duty_ids:
            return []
        rows = self._all("SELECT code, name FROM ncs_duties WHERE code IN :codes", codes=list(duty_ids))
        return [Duty(id=r.code, name=r.name) for r in rows]

    def list_links(
        self, duty_ids: list[str] | None = None, course_ids: list[str] | None = None
    ) -> list[DutyCourseLink]:
        if duty_ids is not None and not duty_ids or course_ids is not None and not course_ids:
            return []
        sql = (
            "SELECT d.code AS duty, c.code AS course, dc.weight FROM duty_courses dc "
            "JOIN ncs_duties d ON d.id = dc.duty_id JOIN courses c ON c.id = dc.course_id WHERE 1 = 1"
        )
        params = {}
        if duty_ids is not None:
            sql += " AND d.code IN :duties"
            params["duties"] = list(duty_ids)
        if course_ids is not None:
            sql += " AND c.code IN :courses"
            params["courses"] = list(course_ids)
        rows = self._all(sql, **params)
        return [DutyCourseLink(duty_id=r.duty, course_id=r.course, weight=float(r.weight)) for r in rows]

    # ---------------- 분석 기록 ----------------
    def is_job_processed(self, job_id: str) -> bool:
        return self._one(
            "SELECT 1 AS ok FROM jobs j WHERE j.code = :code AND ("
            "EXISTS (SELECT 1 FROM job_track_matches m WHERE m.job_id = j.id AND m.job_rank IS NOT NULL) OR "
            "EXISTS (SELECT 1 FROM roadmaps r WHERE r.job_id = j.id AND r.user_id IS NULL AND r.job_rank = 1))",
            code=job_id,
        ) is not None

    def is_duty_processed(self, duty_id: str) -> bool:
        return self._one(
            "SELECT 1 AS ok FROM duty_courses dc JOIN ncs_duties d ON d.id = dc.duty_id WHERE d.code = :code LIMIT 1",
            code=duty_id,
        ) is not None

    # ------------------------------------------------------------------
    # 직업 → 직무 저장 (job_duties, 기존 것은 지우고 새로)
    #   - [A] 직무 찾기가 끝나자마자 저장 → 화면의 '이 직업에 필요한 직무'(GET /roadmap/duties)도 여기서 읽음
    #   - relevance_score: 그래프에서 계산한 연관 점수 (0~100, 없으면 NULL)
    #   - required_count : DB 기본값 1
    #   - sort_order     : 찾은 순서
    # ------------------------------------------------------------------
    def save_job_duties(self, job_id: str, duties: list[Duty]) -> None:
        with self._engine.begin() as conn:
            job_pk = self._pk(conn, "jobs", job_id)
            if job_pk is None:
                logger.warning("    [DB] jobs에 없는 직업이라서 저장 안 함: %s", job_id)
                return
            duty_pks = self._pks(conn, "ncs_duties", [d.id for d in duties])
            conn.execute(text("DELETE FROM job_duties WHERE job_id = :job"), {"job": job_pk})
            saved = 0
            for order, d in enumerate(duties):
                if d.id not in duty_pks:
                    logger.warning("    [DB] ncs_duties에 없는 직무라서 건너뜀: %s %s", d.id, d.name)
                    continue
                conn.execute(
                    text(
                        "INSERT INTO job_duties (job_id, duty_id, relevance_score, sort_order) "
                        "VALUES (:job, :duty, :score, :ord)"
                    ),
                    {"job": job_pk, "duty": duty_pks[d.id], "score": d.relevance, "ord": order},
                )
                saved += 1
        logger.info("    [DB] job_duties 저장: 직업 %s → 직무 %d개", job_id, saved)

    # ------------------------------------------------------------------
    # 직무 → 과목 저장 (duty_courses, 기존 것은 지우고 새로)
    #   - weight: 그래프 기여도 (0 초과 1 이하, 소수 4자리)
    # ------------------------------------------------------------------
    def save_duty_links(self, duty_id: str, links: list[DutyCourseLink]) -> None:
        with self._engine.begin() as conn:
            duty_pk = self._pk(conn, "ncs_duties", duty_id)
            if duty_pk is None:
                logger.warning("    [DB] ncs_duties에 없는 직무라서 저장 안 함: %s", duty_id)
                return
            course_pks = self._pks(conn, "courses", [l.course_id for l in links])
            conn.execute(text("DELETE FROM duty_courses WHERE duty_id = :duty"), {"duty": duty_pk})
            saved = 0
            for l in links:
                weight = round(min(max(l.weight, 0.0), 1.0), 4)
                if l.course_id not in course_pks or weight <= 0:
                    logger.warning("    [DB] 저장 안 함 (과목 없음 또는 기여도 0): %s %.4f", l.course_id, l.weight)
                    continue
                conn.execute(
                    text("INSERT INTO duty_courses (duty_id, course_id, weight) VALUES (:duty, :course, :w)"),
                    {"duty": duty_pk, "course": course_pks[l.course_id], "w": weight},
                )
                saved += 1
        logger.info("    [DB] duty_courses 저장: 직무 %s → 과목 %d개", duty_id, saved)

    # ------------------------------------------------------------------
    # 직업의 관련 과목 (배치가 로드맵 만들 때 씀)
    #   - 배치가 저장한 결과만 읽음: job_duties → duty_courses 로 이어진 과목 + 기여도
    #   - weight: 직무들과의 기여도 중 최고값
    #   - 학기, 학점, 필수는 비워 둠 (배치가 그래프 파일에서 채움)
    # ------------------------------------------------------------------
    def list_roadmap_courses(self, job_id: str) -> list[RoadmapCourse]:
        rows = self._all(
            "SELECT c.code, MAX(dc.weight) AS weight "
            "FROM job_duties jd JOIN jobs j ON j.id = jd.job_id "
            "JOIN duty_courses dc ON dc.duty_id = jd.duty_id "
            "JOIN courses c ON c.id = dc.course_id "
            "WHERE j.code = :code GROUP BY c.id, c.code",
            code=job_id,
        )
        return [RoadmapCourse(course_id=r.code, credit=None, semester_no=None, weight=float(r.weight)) for r in rows]

    # ------------------------------------------------------------------
    # 직업 로드맵 저장 (roadmaps + roadmap_courses, 기존 것은 지우고 새로)
    #   - roadmaps       : 직업 × 트랙 세트 순위(job_rank)마다 1행, user_id = NULL
    #                      job_rank 1 = 기본 로드맵 (1위 트랙 세트), 2부터 = 그 순위 트랙 세트를 골랐을 때
    #   - roadmap_courses: 배치(RoadmapPlanner)가 정한 {과목: semester_no}
    # ------------------------------------------------------------------
    def save_job_roadmap(self, job_id: str, placements: dict[str, int], job_rank: int = 1) -> None:
        with self._engine.begin() as conn:
            job_pk = self._pk(conn, "jobs", job_id)
            if job_pk is None:
                logger.warning("    [DB] jobs에 없는 직업이라서 로드맵 저장 안 함: %s", job_id)
                return
            row = conn.execute(
                text("SELECT id FROM roadmaps WHERE job_id = :job AND user_id IS NULL AND job_rank = :rank"),
                {"job": job_pk, "rank": job_rank},
            ).first()
            if row:
                roadmap_pk = row.id
                conn.execute(text("UPDATE roadmaps SET updated_at = CURRENT_TIMESTAMP WHERE id = :id"), {"id": roadmap_pk})
            else:
                result = conn.execute(
                    text("INSERT INTO roadmaps (user_id, job_id, job_rank) VALUES (NULL, :job, :rank)"),
                    {"job": job_pk, "rank": job_rank},
                )
                roadmap_pk = result.lastrowid
            conn.execute(text("DELETE FROM roadmap_courses WHERE roadmap_id = :rid"), {"rid": roadmap_pk})
            course_pks = self._pks(conn, "courses", list(placements))
            saved = 0
            for code, semester_no in placements.items():
                if code not in course_pks or not 1 <= semester_no <= 8:
                    logger.warning("    [DB] 로드맵에 안 넣음 (과목 없음 또는 학기 범위 밖): %s %s", code, semester_no)
                    continue
                conn.execute(
                    text("INSERT INTO roadmap_courses (roadmap_id, course_id, semester_no) VALUES (:rid, :course, :sem)"),
                    {"rid": roadmap_pk, "course": course_pks[code], "sem": semester_no},
                )
                saved += 1
        logger.info("    [DB] roadmaps 저장: 직업 %s 로드맵(세트 %d위) → 과목 %d개", job_id, job_rank, saved)

    def get_job_roadmap(self, job_id: str, job_rank: int = 1) -> dict[str, int]:
        rows = self._all(
            "SELECT c.code, rc.semester_no FROM roadmap_courses rc "
            "JOIN roadmaps r ON r.id = rc.roadmap_id JOIN jobs j ON j.id = r.job_id "
            "JOIN courses c ON c.id = rc.course_id "
            "WHERE j.code = :code AND r.user_id IS NULL AND r.job_rank = :rank",
            code=job_id, rank=job_rank,
        )
        return {r.code: r.semester_no for r in rows}

    def has_job_roadmap(self, job_id: str, job_rank: int = 1) -> bool:
        """이 순위 트랙 세트의 로드맵을 저장한 적 있는지 (과목 0개여도 행이 있으면 True)"""
        return self._one(
            "SELECT 1 AS ok FROM roadmaps r JOIN jobs j ON j.id = r.job_id "
            "WHERE j.code = :code AND r.user_id IS NULL AND r.job_rank = :rank LIMIT 1",
            code=job_id, rank=job_rank,
        ) is not None

    # ------------------------------------------------------------------
    # 직업 추천 트랙 (예전 job_tracks 표 → 지금은 job_track_matches)
    #   - 저장: 트랙 세트 저장소(DBTrackComboStore)가 세트 전부를 job_track_matches에 저장하므로 여기서는 안 씀
    #   - 읽기: 1위 세트(job_rank = 1)의 트랙 이름 (학과면 1개)
    # ------------------------------------------------------------------
    def save_job_tracks(self, job_id: str, track_names: list[str]) -> None:
        logger.info("    [DB] 추천 트랙 %s → job_track_matches는 트랙 세트 저장소가 저장 (여기서는 안 씀)", track_names)

    def list_job_tracks(self, job_id: str) -> list[str]:
        rows = self._all(
            "SELECT DISTINCT t.id, t.name FROM job_track_matches m JOIN jobs j ON j.id = m.job_id "
            "JOIN tracks t ON t.id IN (m.track1_id, m.track2_id) "
            "WHERE j.code = :code AND m.job_rank = 1 ORDER BY t.id",
            code=job_id,                                    # 학과 세트는 track2가 NULL → 1개
        )
        return [r.name for r in rows]

    def track_groups(self) -> dict[str, str]:
        """트랙 코드 → 소속 이름 (tracks.department_id → departments.name, track_import가 CSV group을 넣음)"""
        rows = self._all("SELECT t.code, d.name FROM tracks t JOIN departments d ON d.id = t.department_id "
                         "WHERE t.code IS NOT NULL")
        return {r.code: r.name for r in rows}

    def mark_job_processed(self, job_id: str) -> None:
        # 트랙 조합(job_track_matches)이 있으면 분석 끝남으로 보기 때문에 따로 쓸 것 없음
        logger.info("    [DB] 직업 %s 분석 끝남 (트랙 조합 저장으로 표시됨)", job_id)

    # ---------------- 내부 도우미 ----------------
    def _all(self, sql: str, **params):
        stmt = text(sql)
        for key, value in params.items():
            if isinstance(value, list):
                stmt = stmt.bindparams(bindparam(key, expanding=True))
        with self._engine.connect() as conn:
            return conn.execute(stmt, params).all()

    def _one(self, sql: str, **params):
        rows = self._all(sql, **params)
        return rows[0] if rows else None

    @staticmethod
    def _pk(conn, table: str, code: str) -> int | None:
        row = conn.execute(text(f"SELECT id FROM {table} WHERE code = :code"), {"code": code}).first()
        return row.id if row else None

    @staticmethod
    def _pks(conn, table: str, codes: list[str]) -> dict[str, int]:
        if not codes:
            return {}
        stmt = text(f"SELECT code, id FROM {table} WHERE code IN :codes").bindparams(bindparam("codes", expanding=True))
        return {r.code: r.id for r in conn.execute(stmt, {"codes": list(codes)})}
