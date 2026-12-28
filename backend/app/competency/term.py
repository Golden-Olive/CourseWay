"""비교과 학기: 프로그램 제목 맨 앞 접두 '[YYYY-N학기]'에서 달력 학기를, 입학연도에서 학생 기준 학기를 계산

- 달력 학기(term): "2026-2" (접두가 없거나 형식이 다르면 None)
- 학생 기준 학기(student_term): (접두 연도 - 입학연도) * 2 + N 번째 학기 → 1학년 1학기 ~ 4학년 2학기 (그 밖이면 None)
- 휴학은 고려하지 않음
"""
import re
from dataclasses import dataclass

_PREFIX = re.compile(r"^\[(\d{4})-([12])학기\]")
MAX_SEMESTER_NO = 8


@dataclass(frozen=True)
class StudentTerm:
    year: int          # 학년 (1~4)
    semester: int      # 학기 (1 또는 2)
    label: str         # "2학년 2학기"


def parse_term(title: str | None) -> tuple[int, int] | None:
    """제목 맨 앞 '[2026-2학기]' → (2026, 2). 접두가 없거나 N이 1·2가 아니면 None"""
    m = _PREFIX.match((title or "").lstrip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def term_text(title: str | None) -> str | None:
    """제목 → "2026-2" (접두가 없으면 None)"""
    term = parse_term(title)
    return f"{term[0]}-{term[1]}" if term else None


def admission_year_of(db_year: int | None, student_id: str | None) -> int | None:
    """입학연도: DB users.admission_year, 없으면 학번 앞 두 자리(가상 학번 규칙: 25xxxxx → 2025), 그것도 숫자가 아니면 None"""
    if db_year:
        return int(db_year)
    sid = student_id or ""
    return 2000 + int(sid[:2]) if len(sid) >= 2 and sid[:2].isdigit() else None


def student_term(title: str | None, admission_year: int | None) -> StudentTerm | None:
    """제목의 학기가 이 학생의 몇 학년 몇 학기인지. 접두·입학연도를 모르거나 입학 전·4-2 이후면 None"""
    term = parse_term(title)
    if term is None or not admission_year:
        return None
    no = (term[0] - admission_year) * 2 + term[1]
    if not 1 <= no <= MAX_SEMESTER_NO:
        return None
    year, semester = (no + 1) // 2, 2 if no % 2 == 0 else 1
    return StudentTerm(year, semester, f"{year}학년 {semester}학기")
