"""학생 데이터 접근 (Repository 패턴)

- 학생 데이터는 지금 JSON 파일(backend/input/students_fake.json)에서 읽음
- 서비스와 라우터는 StudentRepository 인터페이스만 알고, 나중에 DB(users, user_completed_courses)로 바꿔도 라우터는 그대로
"""
import json
from pathlib import Path
from typing import Protocol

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
