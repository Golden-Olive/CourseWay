"""이어 묻기 규칙 (코드, LLM 없음): 앞 질문의 값을 이어받을지 정함

- LLM은 질문에 직접 나온 값만 뽑고, 이어받기는 여기서 정함 (LLM이 앞 값을 멋대로 붙이던 문제를 막음)
- 규칙
  1. 이어지는 말인지: LLM이 follow_up이라 했거나, (이름이 하나도 없고 짧은 질문이고 앞 대화가 있음)
  2. 이번 질문에 직업·트랙·과목·직무 이름이 직접 나오면 앞 값을 전부 버림 (새 질문)
  3. 이어지는 말이면, 이 종류의 질문에 필요한 칸 중 비어 있는 것만 앞 값으로 채움
  4. 학년만 바꿔 물으면(3학년은요?) 앞의 학기는 이어받지 않음
- 이어받은 값은 응답의 inherited로 알려 줌 (화면에 "앞 질문의 ○○ 기준"으로 보여 줄 수 있게)
"""
from dataclasses import replace

from ..models import Intent, SearchContext, SearchQuery
from .resolver import name_key

ENTITY_SLOTS = ("job", "track", "course", "duty")
SHORT_QUESTION = 20          # 이름 없이 이 글자 수 이하면 이어지는 말로 봄

# 질문 종류별로 이어받을 수 있는 칸
CARRY = {
    Intent.SEMESTER_COURSES: ("job", "year", "term"),
    Intent.ROADMAP: ("job",),
    Intent.TRACK_COURSES: ("track",),
    Intent.COURSE_INFO: ("course", "track", "job"),
    Intent.JOB_INFO: ("job",),
    Intent.DUTY_INFO: ("duty",),
}


def _has_context(context: SearchContext) -> bool:
    return any(getattr(context, s) is not None for s in (*ENTITY_SLOTS, "year", "term"))


def _names_something(query: SearchQuery) -> bool:
    return any(getattr(query, s) for s in ENTITY_SLOTS) or bool(query.interest)


def is_follow_up(query: SearchQuery, context: SearchContext) -> bool:
    if not _has_context(context) or query.intent not in CARRY:
        return False
    if _names_something(query):
        return False
    return query.follow_up or len(name_key(query.question)) <= SHORT_QUESTION


def carry_over(query: SearchQuery, context: SearchContext) -> tuple[SearchQuery, dict]:
    """(값을 이어받은 질문, 이어받은 값)"""
    follow = is_follow_up(query, context)
    query = replace(query, follow_up=follow)
    if not follow:
        return query, {}
    inherited = {}
    for slot in CARRY[query.intent]:
        if getattr(query, slot) is not None or getattr(context, slot) is None:
            continue
        if slot == "term" and query.year is not None:
            continue                                  # 학년만 바꿨으면 학기는 새로 (3학년은요? → 3학년 전체)
        inherited[slot] = getattr(context, slot)
    return replace(query, **inherited), inherited
