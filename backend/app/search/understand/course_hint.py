"""과목 이름이 그대로 나온 질문 바로잡기 (코드 규칙, LLM 없음)

"데이터마이닝 알려줘"처럼 과목 이름이 글자 그대로 있는데 LLM이 개념 질문(knowledge)으로 분류하면
DB의 과목 정보를 놔두고 웹으로 가 버림 → 과목 질문으로 고침
- 직업·트랙·과목·직무가 이미 뽑혔거나, 비교·이유를 묻는 말(차이, 비교, 왜 …)이 있으면 그대로 둠
- 이름 말고 남은 말이 짧을 때만 고침 (긴 질문은 개념 질문일 수 있음)
"""
from dataclasses import replace

from ..models import Intent, SearchQuery
from .entity_search import EntityResolver
from .resolver import name_key

FIXABLE = {Intent.KNOWLEDGE, Intent.JOB_INFO, Intent.JOB_FINDER}
MAX_REST = 8                                   # 과목 이름을 뺀 나머지 말(공백 뺀 글자 수)의 최대 길이
NOT_COURSE_ASK = ("차이", "비교", "왜", "어떻게", "vs", "추천", "뭐가")


def correct_intent(query: SearchQuery, courses: EntityResolver) -> SearchQuery:
    if query.intent not in FIXABLE or any((query.job, query.track, query.course, query.duty)):
        return query
    if any(w in query.question for w in NOT_COURSE_ASK):
        return query
    m = courses.match(query.question, fuzzy=False)
    if m.kind != "one":
        return query
    name = m.names[0]
    rest = name_key(query.question).replace(name_key(name), "", 1)
    if len(rest) > MAX_REST:
        return query
    return replace(query, intent=Intent.COURSE_INFO, course=name)
