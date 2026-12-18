"""카드 데이터 만들기 (Presenter): 저장소 행 → 화면용 dict, 이수구분 뱃지
- handlers가 같은 모양의 카드를 만들 때 공통으로 씀
"""
from app.repositories.search_repository import CourseRow

from ..models import SEMESTER_NAMES

BADGE = {"전공필수": "전필", "전공선택": "전선", "교양필수": "교필", "교양선택": "교선", "일반선택": "일선", "전공기초": "전기"}
# 그래프 이수구분 → 화면 이수구분 (그래프에는 전공기초가 따로 있음)
ISU_CATEGORY = {"전필": "전공필수", "전선": "전공선택", "전기": "전공기초", "교필": "교양필수", "선필교": "교양선택", "일교": "교양선택"}
CATEGORY_ORDER = ["전공필수", "교양필수", "전공선택", "교양선택", "일반선택"]


def short(text: str, limit: int) -> str:
    """긴 설명 줄이기 (그래프 원문 설명은 길어서 카드에는 앞부분만)"""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def course_out(c: CourseRow) -> dict:
    return {"code": c.code, "name": c.name, "credits": c.credits,
            "tag": BADGE.get(c.category or "", ""), "job_related": c.job_related}


def semester_out(no: int, rows: list[CourseRow]) -> dict:
    courses = [c for c in rows if c.semester_no == no]
    return {"term": SEMESTER_NAMES[no - 1], "count": len(courses),
            "credits": sum(c.credits or 0 for c in courses), "courses": [course_out(c) for c in courses]}


def course_line(c: CourseRow) -> str:
    tags = [BADGE.get(c.category or "", "")] + (["직업 관련"] if c.job_related else [])
    tags = [t for t in tags if t]
    return c.name + (f"({', '.join(tags)})" if tags else "")
