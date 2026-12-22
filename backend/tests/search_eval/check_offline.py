"""오프라인 점검 (DB·OpenAI 없이, 몇 초): 이름 찾기 규칙, 이어 묻기 규칙, 묶음 답변 흐름

backend 폴더에서 실행:
    python -m tests.search_eval.check_offline
- 가짜 LLM(규칙으로 질문을 읽음) + 가짜 임베딩(글자 조각 해시) + input/courses.json으로 만든 가짜 저장소를 씀
- 실제 검색 품질은 run_eval.py(실제 DB·LLM)로 재고, 여기서는 코드가 약속대로 움직이는지만 봄
"""
import re
import zlib

import numpy as np

from app.repositories.search_repository import CourseDetail, JobRow
from app.search import build_search_service
from app.search.models import Intent, SearchContext, SearchQuery
from app.search.understand.context import carry_over
from app.search.understand.entity_index import KindIndex
from app.search.understand.entity_search import EntityResolver

from .cases import course_names

NAMES = course_names()


# ----------------------------------------------------------------------
# 가짜 부품
# ----------------------------------------------------------------------
class FakeEmbedder:
    model, dimensions = "fake", 128

    def embed(self, texts):
        out = []
        for t in texts:
            v = np.zeros(self.dimensions, dtype=np.float32)
            s = re.sub(r"\s", "", t.lower())
            for i in range(len(s) - 1):
                v[zlib.crc32(s[i:i + 2].encode()) % self.dimensions] += 1
            out.append(v.tolist())
        return out


def _unit_vecs(names):
    vecs = np.asarray(FakeEmbedder().embed(names), dtype=np.float32)
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


def fake_index(aliases):
    emb = FakeEmbedder()
    vecs = np.asarray(emb.embed(NAMES), dtype=np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    return KindIndex(NAMES, aliases, vecs, None), emb


class FakeRepo:
    def list_jobs(self): return [JobRow("J1", "SW 개발자"), JobRow("J2", "UI/UX 개발자")]   # 웹 개발자는 일부러 없음 (NCS 직업 목록과 같음)
    def job_duty_map(self): return {}
    def list_track_names(self): return ["웹공학트랙"]
    def list_course_names(self): return NAMES
    def list_duty_names(self): return []
    def job_roadmap(self, code): return []
    def job_tracks(self, code): return []
    def track_courses(self, name): return []
    def duty_detail(self, name): return None

    def course_variants(self, name):
        return [CourseDetail(f"X{i}", name, 3, None, [7], [("모바일소프트웨어트랙", "전공필수")], []) for i, n in enumerate([name])]


class FakeLLM:
    """질문을 규칙으로 읽는 가짜 LLM (intent 프롬프트 / 답변 프롬프트 구분)"""

    def chat(self, prompt, system=""): return ""

    def chat_json(self, prompt):
        if prompt.startswith("한성대학교 학생의 진로"):
            q = re.search(r"질문: (.*)\n형식", prompt).group(1)
            if re.search(r"선수|언제|몇 학년", q):
                course = re.sub(r"\s*(언제|몇 학년|선수).*$", "", q).strip() or None
                if course and course.endswith("은") or course in ("", None):
                    course = None
                return {"intent": "course_info", "course": course, "follow_up": course is None}
            return {"intent": "knowledge"}
        return {"answer": "정리해서 알려드릴게요.", "follow_ups": []}


def check(label, ok):
    print(("OK  " if ok else "FAIL"), label)
    return ok


def main() -> None:
    results = []

    # --- 이름 찾기 규칙 ---------------------------------------------------
    idx, emb = fake_index({"모바일 캡스톤디자인": ["캡디"], "빅데이터 캡스톤디자인": ["캡디"], "운영체제": ["OS", "운체"], "데이터베이스": ["DB", "디비"]})
    r = EntityResolver(NAMES, group_ok=True, index=idx, embedder=emb)
    results.append(check("정확한 이름 → one", r.match("운영체제").kind == "one"))
    m = r.match("캡스톤디자인")
    cap = [n for n in NAMES if "캡스톤" in n]
    results.append(check(f"캡스톤디자인 → group ({len(m.names)}개)", m.kind == "group" and set(cap) >= set(m.names) and len(m.names) >= 10))
    results.append(check("별칭 OS → 운영체제", r.match("OS").names == ("운영체제",)))
    results.append(check("별칭 디비 → 데이터베이스", r.match("디비").names == ("데이터베이스",)))
    m = r.match("캡디")
    results.append(check("별칭 캡디 → 캡스톤 묶음", m.kind == "group" and len(m.names) == 2))
    results.append(check("오타 운영제 → 운영체제", r.match("운영제").names[:1] == ("운영체제",)))
    results.append(check("띄어쓰기 소프트웨어 공학 → 소프트웨어공학", r.match("소프트웨어 공학").names[:1] == ("소프트웨어공학",)))
    results.append(check("너무 많은 묶음(프로그래밍) → 되묻기", r.match("프로그래밍").kind == "ask"))
    results.append(check("엉뚱한 말 → none 또는 ask", r.match("zzzzqqq").kind in ("none", "ask")))
    r2 = EntityResolver(NAMES, group_ok=False)
    results.append(check("묶음 끄면(직업·트랙) 캡스톤디자인 → one 아님", r2.match("캡스톤디자인").kind != "one" or r2.match("캡스톤디자인").names[0] in cap))
    results.append(check("resolve 호환: (이름, 후보)", r2.resolve("운영체제") == ("운영체제", [])))

    jobs = ["SW 개발자", "UI/UX 개발자", "인공지능 개발자", "로봇 개발자", "핀테크 개발자"]
    jr = EntityResolver(jobs, group_ok=False, index=KindIndex(jobs, {}, _unit_vecs(jobs), None), embedder=FakeEmbedder())
    results.append(check("없는 직업(웹 개발자)은 비슷한 직업으로 바꾸지도, 되묻지도 않고 다음 단계로", jr.match("웹 개발자").kind == "none" and jr.resolve("웹 개발자") == (None, [])))
    results.append(check("점수가 아주 높으면 DB 직업으로 확정 (띄어쓰기만 다름)", jr.resolve("SW개발자")[0] == "SW 개발자"))
    results.append(check("점수가 애매하면 DB에 없는 것으로 보고 다음 단계로 (되묻지 않음)", jr.match("인공지능개발").kind in ("one", "none")))
    results.append(check("있는 직업은 그대로", jr.match("인공지능 개발자").names == ("인공지능 개발자",)))

    # --- 이어 묻기 규칙 ---------------------------------------------------
    ctx = SearchContext(intent="semester_courses", job="웹 개발자", year=2, term=1)
    q, inh = carry_over(SearchQuery("3학년은요?", Intent.SEMESTER_COURSES, year=3), ctx)
    results.append(check("3학년은요? → 직업만 이어받고 학기는 버림", inh == {"job": "웹 개발자"} and q.term is None and q.year == 3))
    q, inh = carry_over(SearchQuery("2학기는?", Intent.SEMESTER_COURSES, term=2), ctx)
    results.append(check("2학기는? → 직업·학년 이어받음", inh == {"job": "웹 개발자", "year": 2}))
    q, inh = carry_over(SearchQuery("운영체제 언제 들어?", Intent.COURSE_INFO, course="운영체제"), ctx)
    results.append(check("과목 이름이 나오면 앞 값 버림", inh == {} and q.job is None))
    q, inh = carry_over(SearchQuery("웹 개발자 로드맵 보여줘", Intent.ROADMAP, job="웹 개발자"), SearchContext(intent="course_info", course="운영체제"))
    results.append(check("새 직업 질문은 앞 과목을 안 가져옴", inh == {} and q.course is None))
    q, inh = carry_over(SearchQuery("졸업 학점 몇 학점이야?", Intent.SCHOOL_INFO), ctx)
    results.append(check("학교 제도 질문은 이어받기 없음", inh == {}))
    q, inh = carry_over(SearchQuery("로드맵 보여줘", Intent.ROADMAP), ctx)
    results.append(check("짧고 이름 없는 질문은 이어지는 말로 봄", inh == {"job": "웹 개발자"}))
    q, inh = carry_over(SearchQuery("기계·로봇·자동차 로드맵 보여줘", Intent.ROADMAP, follow_up=True), ctx)
    results.append(check("직업 이름이 아닌 다른 말이 있으면 앞 직업을 안 가져옴 (LLM이 이어지는 말이라 해도)", inh == {} and q.job is None))
    q, inh = carry_over(SearchQuery("직업기준말고 딴거 없어?", Intent.SEMESTER_COURSES, follow_up=True), ctx)
    results.append(check("이어 묻기 말 말고 다른 말이 있으면 LLM이 이어지는 말이라 해도 이어받지 않음", inh == {} and not q.follow_up))
    q, inh = carry_over(SearchQuery("2학기는?", Intent.SEMESTER_COURSES, term=2, follow_up=False), ctx)
    results.append(check("이어 묻기 말만 있으면 LLM이 아니라고 해도 이어받음 (LLM 판단은 안 봄)", inh.get("job") == "웹 개발자" and q.follow_up))
    from app.search.understand.intent import IntentParser
    results.append(check("질문 이해 프롬프트는 이전 질문 종류를 따르라고 하지 않음",
                         "이전 질문 종류를 따를 것" not in IntentParser.PROMPT and "{prev_intent}" not in IntentParser.PROMPT))
    for text in ["선수과목은?", "그럼 4학년 2학기 과목 추천해줘", "1학년 때 들을 과목", "전체 로드맵 보여줘", "필요한 직무는 뭐야?"]:
        results.append(check(f"이어 묻기 말만 있으면 이어지는 말: {text}", carry_over(SearchQuery(text, Intent.ROADMAP), ctx)[1] == {"job": "웹 개발자"}))

    # --- 전체 흐름: 모바일 캡스톤 → 캡스톤디자인 ----------------------------
    service = build_search_service(FakeRepo(), FakeLLM(), None, lambda: None, cache_size=0, embedder=emb,
                                   index=type("I", (), {"model": "fake", "dimensions": 128, "kind": lambda self, k: idx if k == "course" else None})())
    a1 = service.ask("모바일 캡스톤디자인 언제 들어요?", SearchContext())
    a2 = service.ask("캡스톤디자인 언제 들어?", a1.context)
    c1, c2 = a1.cards[0].data, a2.cards[0].data
    results.append(check("모바일 캡스톤디자인 → 1개", not c1["group"] and c1["name"] == "모바일 캡스톤디자인"))
    results.append(check(f"캡스톤디자인 → 모든 캡스톤 과목 ({len(c2['variants'])}개)", c2["group"] and {v['name'] for v in c2["variants"]} >= set(cap[:10])))
    a3 = service.ask("선수과목은?", a2.context)
    results.append(check("선수과목은? → 앞의 캡스톤디자인 묶음 기준", a3.inherited.get("course") == "캡스톤디자인" and a3.cards[0].data["group"]))
    a4 = service.ask("운영체제 언제 들어?", a2.context)
    results.append(check("새 과목을 말하면 앞 값을 안 가져옴", not a4.inherited and a4.cards[0].data["name"] == "운영체제"))

    from app.search.handlers import SemesterCoursesHandler, RoadmapHandler
    from app.search.sources import build_sources
    src = build_sources(type("R", (), {**{k: getattr(FakeRepo, k) for k in dir(FakeRepo) if not k.startswith("_")}})(), None, None)
    roadmap = RoadmapHandler(src)
    h = SemesterCoursesHandler(src, roadmap)
    out = h.handle(SearchQuery("웹 개발자 2학년 때 뭐 들어?", Intent.SEMESTER_COURSES, job="웹 개발자", year=2))
    results.append(check("DB에 없는 직업은 핸들러가 None → 지식그래프·웹(CRAG)으로 넘어감", out is None))
    out = h.handle(SearchQuery("SW 개발자 로드맵 보여줘", Intent.ROADMAP, job="SW 개발자"))
    results.append(check("DB에 있는데 로드맵이 없는 직업 → 만드는 중 카드 (답변 LLM 안 부름)",
                         out is not None and out.cards[0].type == "roadmap_building"
                         and out.cards[0].data["job"]["code"] == "J1" and out.fixed_answer is not None))
    out = h.handle(SearchQuery("SW 개발자 2학년 때 뭐 들어?", Intent.SEMESTER_COURSES, job="SW 개발자", year=2))
    results.append(check("학년 질문도 로드맵이 없으면 만드는 중 카드", out is not None and out.cards[0].type == "roadmap_building"))
    from app.search import models as sm
    from app.search.service import SearchService
    building = sm.SearchAnswer("만드는 중", [], [sm.Card("roadmap_building", {})], [], [], sm.Route.DB, sm.SearchContext(), {})
    done = sm.SearchAnswer("로드맵", [], [sm.Card("roadmap", {})], [], [], sm.Route.DB, sm.SearchContext(), {})
    results.append(check("만드는 중 답은 캐시에 저장 안 함 (다 만든 뒤 다시 물으면 새 답)",
                         not SearchService.cacheable(building) and SearchService.cacheable(done)))

    # --- 직업 없이 학기 질문 → 되묻지 않고 일반 추천 (교육과정, 학부별)
    from app.repositories.search_repository import SemesterPick
    picks = [SemesterPick("자료구조", 3, 3, "컴퓨터공학부", 5, 0, 1), SemesterPick("컴퓨터구조", 3, 3, "컴퓨터공학부", 4, 0, 2),
             SemesterPick("논리회로", 3, 3, "기계전자공학부", 1, 1, 5), SemesterPick("C프로그래밍", 3, 3, "미분류", 2, 0, 3)]
    Picky = type("R", (), {**{k: getattr(FakeRepo, k) for k in dir(FakeRepo) if not k.startswith("_")},
                           "semester_picks": lambda self, nos: [p for p in picks if p.semester_no in nos],
                           "jobs_with_roadmap": lambda self, n: ["UI/UX 개발자"]})
    psrc = build_sources(Picky(), None, None)
    ph = SemesterCoursesHandler(psrc, RoadmapHandler(psrc))
    out = ph.handle(SearchQuery("2학년 1학기에 뭐 들으면 좋아?", Intent.SEMESTER_COURSES, year=2, term=1))
    groups = [s["term"] for s in out.cards[0].data["semesters"]] if out and out.cards else []
    results.append(check("직업 없이 학기 질문 → 학부별 일반 추천 (점수 높은 학부 먼저, 미분류는 기타로 맨 뒤)",
                         groups == ["기계전자공학부", "컴퓨터공학부", "기타"] and out.fixed_answer is None))
    results.append(check("학부 안에서는 점수순 (선수과목 많은 컴퓨터구조가 자료구조보다 앞)",
                         [c["name"] for c in out.cards[0].data["semesters"][1]["courses"]] == ["컴퓨터구조", "자료구조"]))
    results.append(check("예시 직업은 로드맵이 저장된 직업 먼저", out.follow_ups[0].startswith("UI/UX 개발자")))
    out = ph.handle(SearchQuery("3학년 때 뭐 들어?", Intent.SEMESTER_COURSES, year=3))
    results.append(check("그 학기 데이터가 없으면 원래대로 직업을 되물음", out is not None and out.fixed_answer is not None))

    # --- 직무 정보: DB에 관련 직업이 없으면(직업 분석 전) 지식그래프의 직업 ↔ 직무 연결로 채움
    from app.repositories.search_repository import DutyDetail
    from app.search.handlers import DutyInfoHandler
    Duty = type("R", (), {**{k: getattr(FakeRepo, k) for k in dir(FakeRepo) if not k.startswith("_")},
                          "list_duty_names": lambda self: ["응용SW엔지니어링"],
                          "duty_detail": lambda self, name: DutyDetail("20010202", name, [], ["화면 구현"], [("자료구조", 0.5)], [])})
    dsrc = build_sources(Duty(), None, None)
    dsrc.graph = type("G", (), {"repo": type("GR", (), {"jobs_of_duty": lambda self, code: ["SW 개발자", "웹 개발자"],
                                                        "course_codes_of_duty": lambda self, code: set(),
                                                        "units_of_duty": lambda self, code: []})(),
                                "catalog": None})()
    out = DutyInfoHandler(dsrc).handle(SearchQuery("응용SW엔지니어링 직무는 어떤거야?", Intent.DUTY_INFO, duty="응용SW엔지니어링"))
    results.append(check("직무 정보: DB에 관련 직업이 없으면 그래프에서 채움 (검색할 수 있는 직업만)",
                         out is not None and out.cards[0].data["jobs"] == ["SW 개발자"] and out.follow_ups[0] == "SW 개발자 로드맵 보여줘"))
    Duty.duty_detail = lambda self, name: DutyDetail("20010202", name, [], ["화면 구현"], [("자료구조", 0.5)], ["UI/UX 개발자"])
    out = DutyInfoHandler(dsrc).handle(SearchQuery("응용SW엔지니어링 직무는 어떤거야?", Intent.DUTY_INFO, duty="응용SW엔지니어링"))
    results.append(check("직무 정보: DB에 직업이 있어도 그래프 직업을 뒤에 더함 (DB 먼저)",
                         out.cards[0].data["jobs"] == ["UI/UX 개발자", "SW 개발자"]))

    # --- 비교과 질문 (DB programs + 비교과 추천 서비스)
    from datetime import datetime as _dt, timedelta as _td
    from app.competency.models import AbilityPick, Program
    from app.search.handlers import ExtracurricularHandler
    now = _dt.utcnow()
    progs = [Program(1, "해커톤", "SW", 30, "u1", apply_start=now - _td(days=3), apply_end=now + _td(days=9)),
             Program(2, "코딩 캠프", "SW", 80, "u2", apply_start=now - _td(days=3), apply_end=now + _td(days=2)),
             Program(3, "지난 특강", "진로", 100, "u3", apply_start=now - _td(days=30), apply_end=now - _td(days=1))]

    class FakeExtra:
        def list_programs(self): return progs
        def recommend(self, job):
            return type("R", (), {"abilities": [AbilityPick("A1", "문제해결능력", 0.9, "설계", "문제처리능력", [(progs[0], 0.8)]),
                                                AbilityPick("A2", "대인관계능력", 0.7, "협업", "팀워크능력", [])]})()
    eh = ExtracurricularHandler(psrc, FakeExtra())
    titles = lambda r: [p["title"] for g in r.cards[0].data["groups"] for p in g["programs"]]
    out = eh.handle(SearchQuery("지금 신청할 수 있는 비교과", Intent.EXTRACURRICULAR))
    results.append(check("비교과: 지금 신청 가능 → 마감 지난 것 빼고 마감 가까운 순", titles(out) == ["코딩 캠프", "해커톤"]))
    out = eh.handle(SearchQuery("포인트 많이 주는 비교과", Intent.EXTRACURRICULAR))
    results.append(check("비교과: 포인트순 → 전체에서 포인트 높은 순", titles(out) == ["지난 특강", "코딩 캠프", "해커톤"]))
    out = eh.handle(SearchQuery("웹 개발자 준비하는 데 도움 되는 비교과 있어?", Intent.EXTRACURRICULAR, job="웹 개발자"))
    results.append(check("비교과: DB에 없는 직업(웹 개발자) → 목록으로 답하고 예시 직업 질문을 붙임",
                         out is not None and "웹 개발자" in out.fallback_answer and out.follow_ups[0].endswith("준비에 도움 되는 비교과")))
    out = eh.handle(SearchQuery("SW 개발자 준비에 도움 되는 비교과", Intent.EXTRACURRICULAR, job="SW 개발자"))
    results.append(check("비교과: 직업이 있으면 직업공통능력 영역별 추천 (비교과 없는 영역은 뺌)",
                         [g["label"] for g in out.cards[0].data["groups"]] == ["문제해결능력 · 문제처리능력"]
                         and out.cards[0].data["job"]["code"] == "J1"))
    results.append(check("비교과: 서비스가 없으면 None → CRAG·일반 지식으로", ExtracurricularHandler(psrc, None).handle(
        SearchQuery("비교과 추천", Intent.EXTRACURRICULAR)) is None))

    # --- 지어내기 검사 / 과목 이름이 그대로 있는 질문
    from app.search.answer.guard import unknown_courses
    from app.search.models import SearchQuery as _SQ
    from app.search.understand.course_hint import correct_intent
    names = {"인공지능", "인공지능개론", "딥러닝", "운영체제", "데이터마이닝", "데이터베이스", "데이터베이스설계"}
    results.append(check("분야 이름으로 쓴 일반 단어(인공지능·딥러닝)는 지어낸 과목으로 안 봄",
                         unknown_courses("인공지능 분야에서 딥러닝이 중요해요", {"운영체제"}, names) == []))
    results.append(check("사실에 없는 진짜 과목(데이터마이닝)은 지어낸 것으로 잡음",
                         unknown_courses("데이터마이닝을 들어요", {"운영체제"}, names) == ["데이터마이닝"]))
    results.append(check("질문에 나온 과목 이름은 지어낸 것으로 안 봄",
                         unknown_courses("데이터마이닝은 4학년이에요", {"운영체제"}, names, "데이터마이닝 알려줘") == []))
    cres = EntityResolver(sorted(names), group_ok=True)
    fixed = correct_intent(_SQ("데이터마이닝 알려줘", Intent.KNOWLEDGE), cres)
    results.append(check("과목 이름만 있는 개념 질문은 과목 질문으로 고침", fixed.intent == Intent.COURSE_INFO and fixed.course == "데이터마이닝"))
    results.append(check("비교 질문은 그대로 둠", correct_intent(_SQ("데이터마이닝이랑 딥러닝 차이가 뭐야?", Intent.KNOWLEDGE), cres).intent == Intent.KNOWLEDGE))
    results.append(check("긴 개념 질문은 그대로 둠", correct_intent(_SQ("운영체제는 실무에서 어떤 역할을 하고 서버 개발에 얼마나 중요한지 알려줘", Intent.KNOWLEDGE), cres).intent == Intent.KNOWLEDGE))

    # --- 종류 확인 (LLM + 임베딩 분류, understand/intent_check.py)
    from concurrent.futures import Future
    from app.search.understand.intent_check import INTENT_EXAMPLES, IntentChecker, Vote, decide
    from .cases import all_cases
    sure = lambda i: Vote(i, 0.80, 0.20)                         # 임베딩이 확신하는 결과
    q = _SQ("데이터마이닝 몇 학점짜리야", Intent.KNOWLEDGE)
    fixed, _ = decide(q, sure(Intent.COURSE_INFO), cres)
    results.append(check("종류 확인: 개념으로 잘못 분류 + 과목 이름 있음 + 임베딩 과목 → 과목 질문", fixed.intent == Intent.COURSE_INFO and fixed.course == "데이터마이닝"))
    results.append(check("종류 확인: LLM과 임베딩이 같으면 그대로", decide(q, sure(Intent.KNOWLEDGE), cres)[0] == q))
    results.append(check("종류 확인: 임베딩 확신이 낮으면 그대로", decide(q, Vote(Intent.COURSE_INFO, 0.80, 0.01), cres)[0].intent == Intent.KNOWLEDGE))
    results.append(check("종류 확인: 이어지는 말은 그대로", decide(_SQ("선수과목은?", Intent.COURSE_INFO, follow_up=True), sure(Intent.KNOWLEDGE), cres)[0].intent == Intent.COURSE_INFO))
    q = _SQ("웹 개발자는 무슨 일 해?", Intent.JOB_INFO, job="웹 개발자")
    results.append(check("종류 확인: LLM 종류에 필요한 값이 있으면 그대로 (직업 정보 + 직업)", decide(q, sure(Intent.ROADMAP), cres)[0].intent == Intent.JOB_INFO))
    q = _SQ("웹 개발자 뭐 들어야 해?", Intent.SEMESTER_COURSES, job="웹 개발자")
    results.append(check("종류 확인: 학년 없는 학기 질문 + 임베딩 로드맵 → 로드맵", decide(q, sure(Intent.ROADMAP), cres)[0].intent == Intent.ROADMAP))
    q = _SQ("웹 개발자랑 앱 개발자 차이가 뭐야?", Intent.KNOWLEDGE, job="웹 개발자")
    results.append(check("종류 확인: 비교 질문은 개념 질문 그대로", decide(q, sure(Intent.JOB_INFO), cres)[0].intent == Intent.KNOWLEDGE))
    q = _SQ("휴학은 몇 학기까지 돼?", Intent.SCHOOL_INFO)
    results.append(check("종류 확인: 학교 제도로 분류한 건 LLM 판단 그대로", decide(q, sure(Intent.KNOWLEDGE), cres)[0].intent == Intent.SCHOOL_INFO))
    q = _SQ("요즘 뜨는 분야가 뭐야?", Intent.KNOWLEDGE)
    results.append(check("종류 확인: 임베딩 종류에 필요한 값(트랙)이 없으면 그대로", decide(q, sure(Intent.TRACK_COURSES), cres)[0].intent == Intent.KNOWLEDGE))

    class BrokenEmbedder:
        model, dimensions = "fake", 128
        def embed(self, texts): raise RuntimeError("API 오류")
    bc = IntentChecker(BrokenEmbedder(), cres)
    q = _SQ("데이터마이닝 몇 학점짜리야", Intent.KNOWLEDGE)
    results.append(check("종류 확인: 임베딩이 고장 나면 LLM 결과 그대로", bc.check(q, bc.start(q.question)) == q))
    late = Future()
    import app.search.understand.intent_check as ic
    ic.WAIT_SEC, saved = 0.01, ic.WAIT_SEC
    results.append(check("종류 확인: 시간 초과면 LLM 결과 그대로", bc.check(q, late) == q))
    ic.WAIT_SEC = saved
    vote = IntentChecker(FakeEmbedder(), cres).classify("자료구조 언제 들어야 해?")
    results.append(check("종류 확인: 임베딩 분류가 종류를 고름", vote is not None and vote.intent == Intent.COURSE_INFO))
    from app.search.understand.intent_check import IntentJudge

    class JudgeLLM:
        def __init__(self, reply): self.reply, self.calls = reply, 0
        def chat(self, prompt, system=""): return ""
        def chat_json(self, prompt):
            self.calls += 1
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply
    q = _SQ("데이터마이닝 몇 학점짜리야", Intent.KNOWLEDGE)
    jb = JudgeLLM({"choice": "B", "reason": "과목 이름이 있음"})
    fixed, _ = decide(q, sure(Intent.COURSE_INFO), cres, IntentJudge(jb))
    results.append(check("LLM 판정: B(임베딩)를 고르면 바꾸고 과목 칸도 채움", fixed.intent == Intent.COURSE_INFO and fixed.course == "데이터마이닝" and jb.calls == 1))
    ja = JudgeLLM({"choice": "A"})
    results.append(check("LLM 판정: A(원래)를 고르면 그대로", decide(q, sure(Intent.COURSE_INFO), cres, IntentJudge(ja))[0] == q))
    jx = JudgeLLM(RuntimeError("API 오류"))
    results.append(check("LLM 판정: 실패하면 그대로", decide(q, sure(Intent.COURSE_INFO), cres, IntentJudge(jx))[0] == q))
    jw = JudgeLLM({"choice": "C"})
    results.append(check("LLM 판정: A·B가 아닌 답이면 그대로 (새 종류 못 고름)", decide(q, sure(Intent.COURSE_INFO), cres, IntentJudge(jw))[0] == q))
    jn = JudgeLLM({"choice": "B"})
    decide(q, sure(Intent.KNOWLEDGE), cres, IntentJudge(jn))
    decide(q, Vote(Intent.COURSE_INFO, 0.80, 0.01), cres, IntentJudge(jn))
    decide(_SQ("선수과목은?", Intent.COURSE_INFO, follow_up=True), sure(Intent.KNOWLEDGE), cres, IntentJudge(jn))
    results.append(check("LLM 판정: 같음·확신 낮음·이어지는 말은 1단계에서 끝 (LLM 안 부름)", jn.calls == 0))
    eval_qs = {t["q"].replace(" ", "") for c in all_cases() for t in c["turns"]}
    overlap = [x for qs in INTENT_EXAMPLES.values() for x in qs if x.replace(" ", "") in eval_qs]
    results.append(check(f"종류 확인: 예시 질문이 채점 질문과 겹치지 않음 (겹침 {overlap})", not overlap))
    results.append(check("종류 확인: 10가지 종류 모두 예시 10개 이상", len(INTENT_EXAMPLES) == 10 and all(len(v) >= 10 for v in INTENT_EXAMPLES.values())))

    # --- 웹 본문 붙이기 (crag_bridge.PageReadingRetriever): Document가 frozen이어도 터지지 않아야 함
    import importlib.util, sys, types
    for mod in ("httpx",):                                  # 이 점검은 네트워크를 안 씀 → 설치 안 된 환경이면 빈 모듈로 대신
        if importlib.util.find_spec(mod) is None:
            sys.modules[mod] = types.ModuleType(mod)
    import app.search.crag_bridge as cb
    from app.crag.models import Document, Source
    class FakeWeb:
        def retrieve(self, q): return [Document(Source.WEB, f"요약{i}", f"https://x/{i}") for i in range(4)]
    saved_page, cb._page_text = cb._page_text, (lambda url: "" if url.endswith("/1") else "본문글")
    try:
        docs = cb.PageReadingRetriever(FakeWeb(), fetch_pages=3).retrieve("웹 개발자 2학년 때 뭐 들어?")
        ok = [d.content for d in docs] == ["요약0\n본문: 본문글", "요약1", "요약2\n본문: 본문글", "요약3"]
    except Exception as e:
        ok = False
        print("   ", e)
    cb._page_text = saved_page
    results.append(check("웹 본문 붙이기: 위 3개에만 본문, 읽기 실패한 건 요약만, 순서 유지 (frozen Document)", ok))

    # --- 마지막 단계 AI 일반 지식 (handlers/general.py)
    from app.search.answer.writer import GENERAL_NOTICE, NO_ANSWER, AnswerWriter
    from app.search.handlers import GeneralKnowledgeHandler
    from app.search.models import HandlerResult, Route
    from app.search.routing import HandlerRouter, build_routes
    from app.search.service import SearchService

    class Miss:
        def handle(self, q): return None
    class Boom:
        def handle(self, q): raise RuntimeError("고장")
    gen = GeneralKnowledgeHandler()
    router = HandlerRouter(build_routes({Intent.SEMESTER_COURSES: Miss()}, Boom(), Miss(), gen))
    out = router.find(_SQ("웹 개발자 2학년 때 뭐 들어?", Intent.SEMESTER_COURSES, job="웹 개발자", year=2))
    results.append(check("AI 일반 지식: DB·CRAG 모두 못 찾으면 마지막에 AI 일반 지식으로", out.route is Route.LLM and out.general))
    out = HandlerRouter(build_routes({}, Miss(), Miss())).find(_SQ("휴학 방법", Intent.SCHOOL_INFO))
    results.append(check("AI 일반 지식: 안 넣으면 예전처럼 못 찾음(none)", out.route is Route.NONE))

    class ScriptLLM:
        def __init__(self): self.prompts = []
        def chat(self, prompt, system=""): return ""
        def chat_json(self, prompt):
            self.prompts.append(prompt)
            if prompt.startswith("한성대학교 학생의 진로"):
                return {"intent": "knowledge"}
            if "근거:" in prompt:
                return {"answer": NO_ANSWER, "follow_ups": []}
            return {"answer": "웹 개발은 보통 자료구조와 데이터베이스를 먼저 공부해요.", "highlights": ["자료구조"], "follow_ups": []}
    w = AnswerWriter(ScriptLLM())
    ans, hl, _ = w.write(_SQ("웹 개발 공부 순서", Intent.KNOWLEDGE), gen.handle(None))
    results.append(check("AI 일반 지식: 답 앞에 '학교 자료가 아님' 안내가 붙음", ans.startswith(GENERAL_NOTICE) and hl == ["자료구조"]))

    class WeakWeb:
        def handle(self, q): return HandlerResult(route=Route.WEB, facts="[1] (웹) 상관없는 글", evidence=True, fallback_answer="x")
    from app.search.understand.intent import IntentParser
    llm = ScriptLLM()
    svc = SearchService(IntentParser(llm), HandlerRouter({Intent.KNOWLEDGE: [WeakWeb(), gen]}), AnswerWriter(llm), general=gen)
    a = svc.ask("웹 개발자 2학년 때 뭐 들어?")
    results.append(check("AI 일반 지식: 웹 근거로 답하지 못하면 일반 지식으로 다시 씀 (LLM 1번 추가)",
                         a.route is Route.LLM and a.answer.startswith(GENERAL_NOTICE) and len(llm.prompts) == 3))
    svc0 = SearchService(IntentParser(llm), HandlerRouter({Intent.KNOWLEDGE: [WeakWeb()]}), AnswerWriter(llm))
    results.append(check("AI 일반 지식: 안 넣으면 예전처럼 '확인된 정보가 없어요'", svc0.ask("웹 개발 뭐 들어?").answer.startswith(NO_ANSWER)))

    # --- 구조 점검: 검색과 배치가 꼬이지 않게 (의존 방향)
    import ast
    from pathlib import Path
    app = Path(__file__).resolve().parents[2] / "app"

    def imports(py: Path) -> list[str]:
        out = []
        for n in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if isinstance(n, ast.ImportFrom):
                out.append(("." * n.level) + (n.module or ""))
            elif isinstance(n, ast.Import):
                out += [a.name for a in n.names]
        return out

    leaks = [str(f.relative_to(app)) for d in ("crag", "batch", "graph") for f in (app / d).rglob("*.py")
             if any("search" in m.split(".") for m in imports(f))]               # app.search, ..search 처럼 "search" 이름 조각이 있는 import
    results.append(check("crag·batch·graph는 search를 import 하지 않음 (의존은 search → crag 한 방향)", not leaks))
    allowed = {"crag_bridge.py", "evidence.py"}           # CRAG 구현을 직접 아는 곳은 여기뿐 (evidence.py는 타입·모델만)
    direct = [f.name for f in (app / "search").rglob("*.py")
              if any(m in ("app.crag.pipeline", "app.crag.web_search", "app.crag.evaluator", "app.crag.graph_retriever")
                     for m in imports(f)) and f.name not in allowed]
    results.append(check("CRAG 파이프라인·검색기를 직접 만드는 검색 코드는 crag_bridge.py 하나뿐", not direct))

    print(f"\n{sum(results)}/{len(results)} 통과")
    raise SystemExit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
