"""학생의 비교과 이수 내역 (지금은 input/students_fake.json의 extracurricular_programs)

- 이수 완료(done): 프로그램 이름이 학생의 이수 완료 프로그램 이름과 같으면 (공백 빼고 소문자로 비교)
- 취득 점수(total): 이수 완료 프로그램 포인트 합
- 목표 점수(goal): graduation_requirements.required_extracurricular_points (없으면 800)
- 나중에 DB(사용자 비교과 이수 표)가 생기면 get만 같은 모양으로 바꾸면 됨
"""
import json
import re
from pathlib import Path

from .models import StudentPrograms

DEFAULT_GOAL = 800


def normalize_title(title: str) -> str:
    return re.sub(r"\s+", "", title or "").lower()


class JsonStudentPrograms:
    def __init__(self, path: Path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self._students = {s["student_id"]: self._parse(s) for s in data["students"]}

    def get(self, student_id: str) -> StudentPrograms | None:
        return self._students.get(student_id)

    @staticmethod
    def _parse(raw: dict) -> StudentPrograms:
        done = [p for p in raw.get("extracurricular_programs") or [] if p.get("completed")]
        goal = (raw.get("graduation_requirements") or {}).get("required_extracurricular_points") or DEFAULT_GOAL
        return StudentPrograms(
            done_titles=frozenset(normalize_title(p.get("name", "")) for p in done),
            total=sum(int(p.get("points") or 0) for p in done),
            goal=int(goal),
        )
