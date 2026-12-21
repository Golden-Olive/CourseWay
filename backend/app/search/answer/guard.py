"""답변 검사 (코드, LLM 없음) — 지어내기 방지와 화면 정리
- unknown_courses : 답변에 나온 과목 이름 중 사실에 없는 것
- strip_citations : [1], [3][5] 같은 근거 번호 지우기
- names_in        : 답변에 나온 이름 전부 찾기 (강조용)
- pick_follow_ups : 이어서 물어보기 고르기
"""
import re

MAX_FOLLOW_UPS = 2
MAX_FOLLOW_UP_CHARS = 30
GENERIC_MAX = 4          # 이 글자 수 이하의 짧은 과목 이름은 분야 이름으로 쓰였을 수 있어 검사에서 뺌 (인공지능, 딥러닝, 논리회로)


def unknown_courses(answer: str, allowed: set[str], course_names: set[str], question: str = "") -> list[str]:
    """답변에 나온 과목 이름 중 사실에 없는 것
    제외: 사실 속 이름의 일부 / 질문에 나온 말 / 다른 과목 이름의 일부 / 짧은 이름(분야 이름으로 쓰였을 수 있음)"""
    found = [n for n in course_names if GENERIC_MAX < len(n) and n in answer]
    return [n for n in found
            if n not in allowed and not any(n in a for a in allowed) and n not in question
            and not any(n != m and n in m for m in course_names)]


def strip_citations(answer: str) -> str:
    """[1], [3][5] 같은 근거 번호를 전부 지움"""
    answer = re.sub(r"\s*\[\d+\]", "", answer)
    return re.sub(r"\s+([.,!?])", r"\1", answer).strip()


def names_in(answer: str, names: set[str]) -> list[str]:
    """답변에 나온 이름 전부 (긴 이름 먼저: '데이터베이스설계' 안의 '데이터베이스'는 따로 세지 않음)"""
    found, taken = [], [False] * len(answer)
    for name in sorted((n for n in names if n), key=len, reverse=True):
        start = answer.find(name)
        while start != -1:
            end = start + len(name)
            if not any(taken[start:end]):
                taken[start:end] = [True] * len(name)
                if name not in found:
                    found.append(name)
            start = answer.find(name, end)
    return found


def pick_follow_ups(defaults: list[str], generated) -> list[str]:
    """정해 둔 질문 1개 + LLM 질문으로 채움 (중복, 너무 긴 것 제외)"""
    out = defaults[:1]
    for q in list(generated or []) + defaults[1:]:
        q = str(q).strip()
        if q and q not in out and len(q) <= MAX_FOLLOW_UP_CHARS:
            out.append(q)
    return out[:MAX_FOLLOW_UPS]
