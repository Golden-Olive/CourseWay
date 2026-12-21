"""채점용 질문 모음

- 정답은 입력 데이터(input/courses.json)에서 규칙으로 뽑음 → 이름을 하나하나 적지 않음
- 한 케이스 = 대화 한 줄기 (turns). 이어 묻기는 turns를 여러 개로 적음
- 각 turn: {"q": 질문, ...기대값}
    intent        : 허용하는 질문 종류 (하나라도 맞으면 통과)
    show_all      : 이 이름들이 모두 답(카드 + 설명)에 나와야 함
    show_any      : 이 중 하나라도 나와야 함
    not_show      : 이 이름들은 나오면 안 됨
    ctx           : 응답 context의 값이 이것과 같아야 함 (예: {"year": 3})
    found         : True면 route가 none, llm(AI 일반 지식)이 아니어야 함 (학교 자료·웹에서 찾아야 함)
- 새 케이스는 아래 make_* 함수에 규칙만 추가하면 됨
"""
import json
import random
from pathlib import Path

INPUT = Path(__file__).resolve().parents[2] / "input" / "courses.json"


def course_names() -> list[str]:
    data = json.loads(INPUT.read_text(encoding="utf-8"))
    return list(dict.fromkeys(c["kwamokname"] for c in data))


def names_containing(term: str, names: list[str]) -> list[str]:
    key = term.replace(" ", "")
    return [n for n in names if key in n.replace(" ", "")]


def typo(name: str) -> str:
    """글자 하나를 빼서 오타를 만듦"""
    s = name.replace(" ", "")
    return s[:len(s) // 2] + s[len(s) // 2 + 1:]


# ----------------------------------------------------------------------
# 1. 과목 이름이 정확할 때 (여러 말투)
# ----------------------------------------------------------------------
EXACT_SAMPLE = ["운영체제", "데이터베이스", "소프트웨어공학", "컴퓨터네트워크", "모바일 캡스톤디자인", "웹프레임워크1",
                "알고리즘", "데이터마이닝", "인공지능 개론", "안드로이드프로그래밍", "객체지향언어1", "Ios프로그래밍"]
EXACT_FORMS = ["{} 언제 들어요?", "{} 몇 학년 몇 학기에 들어?", "{} 선수과목이 뭐야?", "{} 알려줘"]


def make_exact(names):
    cases = []
    pool = [n for n in names if n not in EXACT_SAMPLE and len(n) >= 4 and len(names_containing(n, names)) == 1]
    picked = [n for n in EXACT_SAMPLE if n in names] + random.sample(pool, 48)   # 직접 고른 것 + 무작위 (seed 고정)
    for i, c in enumerate(picked):
        form = EXACT_FORMS[i % len(EXACT_FORMS)]
        cases.append({"id": f"exact-{i}", "cat": "과목_정확한이름",
                      "turns": [{"q": form.format(c), "intent": ["course_info"], "show_all": [c], "found": True}]})
    return cases


# ----------------------------------------------------------------------
# 2. 오타·띄어쓰기
# ----------------------------------------------------------------------
def make_typo(names):
    cases = []
    pool = [n for n in names if len(n.replace(" ", "")) >= 5 and len(names_containing(n, names)) == 1]
    fixed = [n for n in ["운영체제", "데이터베이스", "소프트웨어공학", "컴퓨터네트워크", "데이터마이닝", "안드로이드프로그래밍"] if n in names]
    for i, c in enumerate(fixed + random.sample(pool, 30)):
        cases.append({"id": f"typo-{i}", "cat": "과목_오타",
                      "turns": [{"q": f"{typo(c)} 언제 들어요?", "intent": ["course_info"], "show_all": [c], "found": True}]})
    for i, (q, c) in enumerate([("소프트웨어 공학 언제 들어?", "소프트웨어공학"), ("컴퓨터 네트워크 몇 학년에 들어?", "컴퓨터네트워크"),
                                ("데이터 베이스 선수과목", "데이터베이스"), ("안드로이드 프로그래밍 언제 들어요", "안드로이드프로그래밍")]):
        if c in names:
            cases.append({"id": f"space-{i}", "cat": "과목_오타",
                          "turns": [{"q": q, "intent": ["course_info"], "show_all": [c], "found": True}]})
    return cases


# ----------------------------------------------------------------------
# 3. 같은 말이 들어간 과목 전체 (묶음)  ← 예: 캡스톤디자인 → 캡스톤 과목 전부
# ----------------------------------------------------------------------
# 이름이 그대로 맞는 과목(컴퓨터네트워크)과 트랙 이름이 같은 말(영어커뮤니케이션)은 묶음 시험에서 뺌 (정답이 하나·트랙이라 기대값이 달라짐)
GROUPS = ["캡스톤디자인", "프레임워크"]
GROUP_FORMS = ["{} 언제 들어?", "{} 과목 뭐 있어?"]


def make_group(names):
    cases = []
    for i, term in enumerate(GROUPS):
        group = names_containing(term, names)
        if len(group) < 2:
            continue
        form = GROUP_FORMS[i % len(GROUP_FORMS)]
        cases.append({"id": f"group-{i}", "cat": "과목_묶음",
                      "turns": [{"q": form.format(term), "intent": ["course_info"], "show_all": group[:6], "found": True}]})
    return cases


# ----------------------------------------------------------------------
# 4. 줄임말·다른 말  (정답은 데이터에 있는 이름만 씀)
# ----------------------------------------------------------------------
ABBREV = [("캡디 언제 들어?", "캡스톤디자인", True), ("OS 언제 들어요?", "운영체제", False), ("디비 언제 들어?", "데이터베이스", False),
          ("자료구조 언제 들어?", "자료구조", False), ("컴구 몇 학년에 들어?", "컴퓨터구조", False), ("네트워크 언제 들어?", "네트워크", True),
          ("알고리즘 언제 들어?", "알고리즘", False), ("소공 언제 들어?", "소프트웨어공학", False), ("AI 개론 언제 들어?", "인공지능 개론", False),
          ("앱 개발 과목은 언제 들어?", "안드로이드프로그래밍", False)]


def make_abbrev(names):
    cases = []
    for i, (q, term, as_group) in enumerate(ABBREV):
        group = names_containing(term, names)
        if not group:
            continue
        turn = {"q": q, "intent": ["course_info"], "found": True}
        if as_group:
            turn["show_all"] = group[:4]
        else:
            turn["show_any"] = group
        cases.append({"id": f"abbrev-{i}", "cat": "과목_줄임말", "turns": [turn]})
    return cases


# ----------------------------------------------------------------------
# 5. 이어 묻기 (새 질문인지 이어지는 질문인지)
# ----------------------------------------------------------------------
def make_followup(names):
    cases = []
    capstone = names_containing("캡스톤디자인", names)
    if "모바일 캡스톤디자인" in names and len(capstone) > 3:
        others = [c for c in capstone if c != "모바일 캡스톤디자인"]
        cases.append({"id": "follow-0", "cat": "이어묻기", "turns": [
            {"q": "모바일 캡스톤디자인 언제 들어요?", "intent": ["course_info"], "show_all": ["모바일 캡스톤디자인"]},
            {"q": "캡스톤디자인 언제 들어?", "intent": ["course_info"], "show_all": others[:4], "found": True}]})
    cases.append({"id": "follow-1", "cat": "이어묻기", "turns": [
        {"q": "웹 개발자 2학년 때 뭐 들어?", "intent": ["semester_courses"], "ctx": {"year": 2}},
        {"q": "3학년은요?", "intent": ["semester_courses"], "ctx": {"year": 3}, "found": True}]})
    cases.append({"id": "follow-2", "cat": "이어묻기", "turns": [
        {"q": "웹 개발자 2학년 때 뭐 들어?", "intent": ["semester_courses"]},
        {"q": "운영체제 언제 들어?", "intent": ["course_info"], "show_any": names_containing("운영체제", names), "ctx": {"course": "운영체제"}}]})
    cases.append({"id": "follow-3", "cat": "이어묻기", "turns": [
        {"q": "운영체제 언제 들어?", "intent": ["course_info"]},
        {"q": "선수과목은?", "intent": ["course_info"], "ctx": {"course": "운영체제"}, "found": True}]})
    cases.append({"id": "follow-4", "cat": "이어묻기", "turns": [
        {"q": "데이터베이스 언제 들어?", "intent": ["course_info"]},
        {"q": "컴퓨터네트워크는?", "intent": ["course_info"], "show_all": ["컴퓨터네트워크"], "not_show": ["데이터베이스 설계"], "found": True}]})
    cases.append({"id": "follow-5", "cat": "이어묻기", "turns": [
        {"q": "웹 개발자 2학년 1학기에 뭐 들어?", "intent": ["semester_courses"], "ctx": {"year": 2, "term": 1}},
        {"q": "2학기는?", "intent": ["semester_courses"], "ctx": {"year": 2, "term": 2}, "found": True}]})
    return cases


# ----------------------------------------------------------------------
# 6. 질문 종류 구분 (말투를 바꿔서)
# ----------------------------------------------------------------------
INTENT_QS = {
    "semester_courses": ["웹 개발자 되려면 2학년 1학기에 뭐 들어야 돼?", "인공지능 개발자 3학년 때 들을 과목 알려줘", "임베디드 개발자 1학년엔 뭐 들어?"],
    "roadmap": ["웹 개발자 로드맵 보여줘", "인공지능 개발자 4년 계획 짜줘", "임베디드 개발자 되려면 전체 어떻게 수강해?"],
    "track_courses": ["모바일소프트웨어트랙 과목 뭐 있어?", "웹공학트랙 필수 과목 알려줘"],
    "job_finder": ["게임 만들고 싶어", "데이터 분석하는 일 하고 싶은데 어떤 직업이 있어?", "로봇 제어에 관심 있어"],
    "job_info": ["인공지능 개발자는 무슨 일 해?", "웹 개발자는 어떤 직무가 필요해?"],
    "duty_info": ["응용SW엔지니어링 직무는 뭐 배워?", "정보시스템 운영 직무 설명해줘"],
    "school_info": ["졸업하려면 몇 학점 들어야 해?", "복수전공 신청 방법 알려줘", "휴학은 몇 학기까지 가능해?"],
    "knowledge": ["백엔드랑 프론트엔드 차이가 뭐야?", "임베디드 개발자는 어떤 역량이 중요해?"],
}


def make_intent():
    cases = []
    for intent, qs in INTENT_QS.items():
        for i, q in enumerate(qs):
            cases.append({"id": f"intent-{intent}-{i}", "cat": f"종류_{intent}",
                          "turns": [{"q": q, "intent": [intent], "found": True}]})
    return cases


def all_cases(seed: int = 0) -> list[dict]:
    random.seed(seed)
    names = course_names()
    return (make_exact(names) + make_typo(names) + make_group(names) + make_abbrev(names)
            + make_followup(names) + make_intent())
