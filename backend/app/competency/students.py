"""학생의 비교과 이수 내역 (DB: users + user_programs, 팀원 user_import가 넣음)

- 학생은 로그인 토큰의 학번(users.login_id)으로 찾음 (주소나 본문으로 학번을 받지 않음)
- 이수 완료(done): user_programs.completed인 프로그램
  * program_id가 있으면 번호로, 없으면 이름(공백 빼고 소문자)으로 맞춤
- 이수 개수(done_count): 이수 완료 프로그램 수 (추천 목록에 없는 것도 포함)
- 이수 목록(done): 이수 완료 프로그램 이름·포인트·종료일 (학생 기록 순서)
- 취득 점수(total): 이수 완료 프로그램 포인트 합
- 목표 점수(goal): 졸업 기준 비교과 포인트 800 (DB에 졸업요건을 저장하지 않아서 상수)
"""
import re

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .models import DoneProgram, StudentPrograms
from .repository import SUMMARY_LEN
from .term import admission_year_of

DEFAULT_GOAL = 800


def normalize_title(title: str) -> str:
    return re.sub(r"\s+", "", title or "").lower()


class DbStudentPrograms:
    def __init__(self, engine: Engine):
        self._engine = engine

    def get(self, student_id: str) -> StudentPrograms | None:
        """학번 → 이수 내역 (없는 학생이면 None, 이수한 게 없으면 빈 내역)"""
        with self._engine.connect() as conn:
            user = conn.execute(text("SELECT admission_year FROM users WHERE login_id = :sid"), {"sid": student_id}).first()
            if user is None:
                return None
            rows = conn.execute(text(
                "SELECT p.program_id, p.name, p.points, p.period_end, g.category, g.summary, g.detail_text, g.run_start, g.run_end "
                "FROM user_programs p JOIN users u ON u.id = p.user_id LEFT JOIN programs g ON g.id = p.program_id "
                "WHERE u.login_id = :sid AND p.completed ORDER BY p.sort_order"
            ), {"sid": student_id}).all()
        return StudentPrograms(
            done_ids=frozenset(r.program_id for r in rows if r.program_id is not None),
            done_titles=frozenset(normalize_title(r.name) for r in rows),
            done_count=len(rows),
            total=sum(int(r.points or 0) for r in rows),
            goal=DEFAULT_GOAL,
            admission_year=admission_year_of(user.admission_year, student_id),
            done=tuple(DoneProgram(r.program_id, r.name, int(r.points or 0), r.period_end, r.category,
                                   (r.summary or (r.detail_text or "")[:SUMMARY_LEN]).strip() or None if r.category is not None else None,
                                   r.run_start, r.run_end) for r in rows),
        )
