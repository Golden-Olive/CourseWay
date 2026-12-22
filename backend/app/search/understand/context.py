"""이어 묻기 규칙 (코드, LLM 없음): 앞 질문의 값을 이어받을지 정함

- LLM은 질문에 직접 나온 값만 뽑고, 이어받기는 여기서 정함 (LLM이 앞 값을 멋대로 붙이던 문제를 막음)
- 규칙 (꼬임을 줄이려고 확실한 이어 묻기만 이어받음)
  1. 이어지는 말인지: 앞 대화가 있고, 이번 질문이 이어 묻기 말(학년·학기·선수과목·로드맵·보여줘·은요 등)로만 되어 있을 때만
     - 예: "3학년은요?", "2학기는?", "선수과목은?", "전체 로드맵 보여줘" → 이어받음
     - LLM의 follow_up 판단이나 질문 길이는 보지 않음 (예전에는 봤는데 엉뚱한 값을 이어받는 일이 많았음)
  2. 이번 질문에 직업·트랙·과목·직무 이름이 직접 나오거나, 이어 묻기 말을 빼고 2글자 이상 남으면 새 질문
     (예: "기계·로봇·자동차 로드맵 보여줘", "직업 기준 말고 딴 거 없어?"는 앞 값을 이어받지 않음)
  * 질문 종류는 이어받지 않음 (LLM이 이번 질문만 보고 정함, intent.py)
  3. 이어지는 말이면, 이 종류의 질문에 필요한 칸 중 비어 있는 것만 앞 값으로 채움
  4. 학년만 바꿔 물으면(3학년은요?) 앞의 학기는 이어받지 않음
- 이어받은 값은 응답의 inherited로 알려 줌 (화면에 "앞 질문의 ○○ 기준"으로 보여 줄 수 있게)
"""
import re
from dataclasses import replace

from ..models import Intent, SearchContext, SearchQuery

ENTITY_SLOTS = ("job", "track", "course", "duty")
LEFTOVER_MIN = 2             # 이어 묻기 말을 빼고 이만큼 남으면 무언가를 새로 가리키는 질문
FOLLOW_WORDS = re.compile(   # 이어 묻기에 흔히 쓰는 말 (이걸 빼고 남는 게 없어야 이어지는 말)
    r"\d+|[일이삼사]학년|[일이]학기|학년|학기|로드맵|전체|선수과목|과목|추천|직무|트랙|"
    r"보여\s*주세요|보여\s*줘|알려\s*주세요|알려\s*줘|해\s*주세요|해\s*줘|주세요|줘|"
    r"그러면|그럼|그리고|그거|그\s*직업|그|다음|이전|나머지|"
    r"무엇|뭐야|뭐|뭘|어떤|무슨|언제|어떻게|어때|돼|되|해|들어|들을|듣|때|필요한|"
    r"은요|는요|이요|요|은|는|이|가|을|를|에|도|만|랑|하고|[?!.,~\s·・/]"
)

# 질문 종류별로 이어받을 수 있는 칸
CARRY = {
    Intent.SEMESTER_COURSES: ("job", "year", "term"),
    Intent.ROADMAP: ("job",),
    Intent.TRACK_COURSES: ("track",),
    Intent.COURSE_INFO: ("course", "track", "job"),
    Intent.JOB_INFO: ("job",),
    Intent.DUTY_INFO: ("duty",),
    Intent.EXTRACURRICULAR: ("job",),
}


def _has_context(context: SearchContext) -> bool:
    return any(getattr(context, s) is not None for s in (*ENTITY_SLOTS, "year", "term"))


def _names_something(query: SearchQuery) -> bool:
    return any(getattr(query, s) for s in ENTITY_SLOTS) or bool(query.interest)


def _leftover(question: str) -> str:
    """질문에서 이어 묻기 말을 뺀 나머지 (예: "기계·로봇·자동차 로드맵 보여줘" → "기계로봇자동차")"""
    return FOLLOW_WORDS.sub("", question or "")


def is_follow_up(query: SearchQuery, context: SearchContext) -> bool:
    if not _has_context(context) or query.intent not in CARRY:
        return False
    if _names_something(query):
        return False
    return len(_leftover(query.question)) < LEFTOVER_MIN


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
