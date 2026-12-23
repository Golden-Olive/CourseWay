"""학생 데이터 접근 (Repository 패턴)

- API는 DB 저장소(DbStudentRepository: users, user_tracks, user_completed_courses)를 씀
  (데이터는 python -m app.user_import 로 input/students_fake.json에서 적재)
- JSON 저장소(JsonStudentRepository)는 DB 없이 돌리는 테스트용으로 남겨 둠
- 서비스와 라우터는 StudentRepository 인터페이스만 앎
- 개인정보 표라 검색·CRAG 저장소에서는 읽지 않음
"""
import json
from pathlib import Path
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.domain.models import Student, TakenCourse


# ======================================================================
# 저장소 인터페이스
# ======================================================================
class StudentRepository(Protocol):
    def get_student(self, student_id: str) -> Student | None:
        """학번으로 학생 1명 찾기 (없으면 None)"""


# ======================================================================
# JSON 파일 저장소
#   - 생성할 때 파일을 한 번 읽어서 {학번: Student}로 보관
#   - 파일이 없거나 JSON 형식이 틀리면 만들 때 오류가 남 (FileNotFoundError, ValueError, KeyError)
#   - 과목 순서는 JSON 순서 그대로 (학기 순)
# ======================================================================
class JsonStudentRepository:
    def __init__(self, path: Path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self._students = {s["student_id"]: self._parse(s) for s in data["students"]}

    def get_student(self, student_id: str) -> Student | None:
        return self._students.get(student_id)

    @staticmethod
    def _parse(raw: dict) -> Student:
        courses = tuple(
            TakenCourse(
                semester=f"{sem['year']}-{sem['semester']}",
                code=c["course_code"],
                name=c["course_name"],
                credits=c["credits"],
                category=c.get("category", ""),
                in_progress=c["status"] == "수강 중",
            )
            for sem in raw["semesters"]
            for c in sem["courses"]
        )
        grade, semester, finished_all = JsonStudentRepository._current_semester(raw.get("completed_through") or {})
        majors = sorted(raw.get("majors") or [], key=lambda m: m.get("order", 0))
        dept = raw.get("entry_department") or {}
        return Student(
            id=raw["student_id"],
            name=raw["name"],
            courses=courses,
            grade=grade,
            semester=semester,
            finished_all=finished_all,
            department=dept.get("name") or raw.get("college"),
            tracks=tuple(m["name"] for m in majors if m.get("kind") == "트랙"),
        )

    @staticmethod
    def _current_semester(ct: dict) -> tuple[int, int, bool]:
        """completed_through → (지금 학년, 학기, 전부 이수 여부)
        - 수강 중(in_progress)이면 그 학기, 이수를 마쳤으면 다음 학기 (2-2까지 이수 → 3-1)
        - 4-2까지 이수했으면 (4, 2, True)
        - 값이 없으면 1학년 1학기
        """
        year, sem = ct.get("year"), ct.get("semester")
        if not year or not sem:
            return 1, 1, False
        if ct.get("in_progress"):
            return year, sem, False
        if (year, sem) >= (4, 2):
            return 4, 2, True
        return (year, sem + 1, False) if sem == 1 else (year + 1, 1, False)


# ======================================================================
# DB 저장소
#   - 학과(department): 전공 중 kind='학과'인 트랙 이름, 없으면 단과대(users.college) → JSON 저장소와 같은 규칙
#   - 트랙(tracks): kind='트랙'인 것만 제1·제2 순서로
#   - 지금 학기: completed_semesters로 계산 (수강 중이면 그 학기, 이수를 마쳤으면 다음 학기, 8이면 4-2 + 전부 이수)
# ======================================================================
def semester_label(semester_no: int) -> str:
    """학기 번호 → 표기 (5 → 3-1)"""
    return f"{(semester_no + 1) // 2}-{2 - semester_no % 2}"


class DbStudentRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def get_student(self, student_id: str) -> Student | None:
        with self._engine.connect() as conn:
            user = conn.execute(text(
                "SELECT id, login_id, name, college, completed_semesters FROM users WHERE login_id = :id"
            ), {"id": student_id}).first()
            if user is None:
                return None
            majors = conn.execute(text(
                "SELECT t.name, t.kind FROM user_tracks ut JOIN tracks t ON t.id = ut.track_id "
                "WHERE ut.user_id = :uid ORDER BY ut.priority"
            ), {"uid": user.id}).all()
            rows = conn.execute(text(
                "SELECT semester_no, COALESCE(uc.course_code, c.code, '') AS code, uc.course_name, uc.credits, "
                "uc.category, uc.in_progress, c.description "
                "FROM user_completed_courses uc LEFT JOIN courses c ON c.id = uc.course_id "
                "WHERE uc.user_id = :uid ORDER BY uc.semester_no, uc.sort_order, uc.id"
            ), {"uid": user.id}).all()

        done = user.completed_semesters or 0
        current = min(done + 1, 8)
        dept = next((m.name for m in majors if m.kind == "학과"), None)
        return Student(
            id=user.login_id,
            name=user.name,
            courses=tuple(
                TakenCourse(semester=semester_label(r.semester_no), code=r.code, name=r.course_name,
                            credits=r.credits, category=r.category or "", in_progress=bool(r.in_progress),
                            description=r.description or "")
                for r in rows
            ),
            grade=(current + 1) // 2,
            semester=2 - current % 2,
            finished_all=done >= 8,
            department=dept or user.college,
            tracks=tuple(m.name for m in majors if m.kind == "트랙"),
        )
