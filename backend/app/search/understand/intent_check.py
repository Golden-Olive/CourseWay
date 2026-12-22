"""질문 종류 검증 (임베딩 + 필요할 때만 LLM 판정): LLM이 고른 종류를 두 번째 의견으로 확인

참고한 연구
- Arora 외 2024, Intent Detection in the Age of LLMs (https://arxiv.org/abs/2410.01627)
- Zaera 외 2025, UDRIL (ACL 2025 Industry, https://aclanthology.org/2025.acl-industry.25)
  → 분류기를 두 개 두고, 불확실하거나 서로 다를 때만 결과를 다시 판단하는 하이브리드 방식
우리 구조에 맞게 바꾼 점
- 논문: 작은 분류기 먼저 → 불확실할 때만 LLM
- 우리: LLM이 종류 분류 + 슬롯 채우기(직업·학년·과목 등)를 같이 하므로 매번 불러야 함
  → 순서를 바꿔 LLM 먼저, 임베딩 분류(예시 질문과 비교)를 검증용으로 옆에 붙임
  → LLM과 동시에 돌려서 기다리는 시간은 거의 늘지 않음, 비용은 임베딩 1번
  → 둘이 다르고 임베딩도 확신할 때만, 논문처럼 LLM에게 두 후보 중 하나를 고르게 함 (LLM 1번 추가)

임베딩 분류: 종류마다 예시 질문을 두고, 새 질문과 가장 비슷한 예시 TOP_K개의 평균 점수로 종류를 고름

판정
  1단계 (코드, AI 호출 없음) — 확실한 경우는 바로 정함
    1. LLM과 임베딩이 같은 종류 → 그대로
    2. 이어지는 말(follow_up) → 그대로 (앞 질문 종류를 따르는 게 맞음)
    3. 임베딩이 확신하지 않음 (점수 < MIN_SCORE 또는 2등과 차이 < MIN_GAP) → 그대로
  2단계 (LLM 판정, IntentJudge) — 둘이 다르고 임베딩도 확신할 때만
    - 넘겨주는 것: 질문, 두 후보(LLM 종류 A / 임베딩 종류 B와 점수), 뽑힌 값, 질문에 그대로 있는 과목 이름,
      각 후보에 필요한 값이 있는지
    - A, B 중 하나만 고름 (새 종류는 못 고름). 확실한 근거가 없으면 A(원래 결과)
    - LLM 판정이 실패하면 → 그대로
  LLM 판정기를 안 넣었을 때(테스트 등)는 2단계 대신 코드 규칙으로 판단
    4. LLM 종류에 필요한 값이 있음 · job_finder·school_info → 그대로
    5. 개념 질문인데 비교·이유를 묻는 말(차이, 비교, 왜 …) → 그대로
    6. 임베딩 종류에 필요한 값이 있으면 → 바꿈
- 실패(임베딩 오류, 시간 초과)하면 LLM 결과를 그대로 씀 → 이 단계가 고장 나도 예전과 똑같이 동작
- 기준 점수는 tests/search_eval 채점 결과를 보고 조정 (서버 로그의 "[검색] 종류 확인" 줄 참고)
"""
import logging
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace

import numpy as np

from app.crag.interfaces import LLM

from ..models import Intent, SearchQuery
from .embedder import Embedder
from .entity_search import EntityResolver
from .resolver import name_key

logger = logging.getLogger(__name__)

TOP_K = 3            # 종류별로 가장 비슷한 예시 몇 개의 평균을 볼지
MIN_SCORE = 0.45     # 임베딩 1등 종류의 점수(코사인)가 이 이상이고
MIN_GAP = 0.04       # 2등 종류와 이만큼 차이 나야 확신한다고 봄
WAIT_SEC = 3.0       # 임베딩 결과를 기다리는 최대 시간 (넘으면 LLM 결과 그대로)
MIN_COURSE_KEY = 3   # 질문 속 과목 이름으로 볼 최소 글자 수 (공백 뺀)

COMPARE_WORDS = ("차이", "비교", "왜", "vs", "뭐가 더", "장단점")
SLOT_INTENTS = {Intent.SEMESTER_COURSES, Intent.ROADMAP, Intent.TRACK_COURSES, Intent.COURSE_INFO,
                Intent.JOB_INFO, Intent.DUTY_INFO}
TRUSTED_OPEN = {Intent.JOB_FINDER, Intent.SCHOOL_INFO, Intent.EXTRACURRICULAR}

# ----------------------------------------------------------------------
# 종류별 예시 질문 (채점 질문 tests/search_eval/cases.py와 겹치면 안 됨 → check_offline이 확인)
# ----------------------------------------------------------------------
INTENT_EXAMPLES: dict[Intent, list[str]] = {
    Intent.SEMESTER_COURSES: [
        "백엔드 개발자 되려면 1학년 2학기에 뭘 수강해야 해?", "데이터 분석가 목표인데 3학년 1학기 과목 추천해줘",
        "보안 전문가 하려면 2학년 때 어떤 과목 들어?", "게임 개발자 4학년 1학기 수강 과목 알려줘",
        "앱 개발자 되고 싶은데 2학년 2학기엔 뭐 들어야 해?", "클라우드 엔지니어 3학년 2학기 시간표 추천",
        "프론트엔드 개발자 1학년 1학기 추천 과목", "AI 엔지니어 목표로 2학년 1학기에 들을 과목",
        "네트워크 관리자 되려면 4학년 때 뭐 들어?", "DB 관리자 3학년 수강 추천해줘",
    ],
    Intent.ROADMAP: [
        "백엔드 개발자 로드맵 알려줘", "데이터 분석가 되려면 4년 동안 뭐 들어야 해?",
        "게임 개발자 전체 수강 계획 보여줘", "보안 전문가 1학년부터 4학년까지 과목 순서",
        "앱 개발자 졸업까지 커리큘럼 짜줘", "클라우드 엔지니어 4년 로드맵",
        "프론트엔드 개발자 학년별 계획 알려줘", "AI 엔지니어 되려면 전체적으로 어떻게 들어?",
        "정보보안 쪽 직업 로드맵 보여줘", "네트워크 엔지니어 수강 로드맵",
    ],
    Intent.TRACK_COURSES: [
        "빅데이터트랙에서 듣는 과목 알려줘", "가상현실트랙 전공 과목 목록",
        "디지털콘텐츠트랙 필수 과목 뭐야?", "인공지능트랙 과목 뭐 있어?",
        "모바일소프트웨어트랙 선택 과목 알려줘", "웹공학트랙에서 3학년 과목",
        "빅데이터 트랙 과목 목록 보여줘", "사이버보안트랙 들어야 하는 과목",
        "AI응용트랙 교과목 알려줘", "가상현실트랙 몇 과목 들어야 해?",
    ],
    Intent.COURSE_INFO: [
        "자료구조 언제 들어야 해?", "컴퓨터구조 몇 학년 과목이야?", "데이터베이스 선수과목 있어?",
        "캡스톤디자인 몇 학점이야?", "운영체제 무슨 내용 배워?", "웹프로그래밍 어느 학기에 열려?",
        "인공지능 개론 몇 학년에 들어?", "알고리즘 과목 설명해줘", "컴퓨터그래픽스 선수 과목 알려줘",
        "모바일프로그래밍 언제 개설돼?", "자바프로그래밍 들으려면 뭐 먼저 들어?", "이산수학 몇 학기 과목이야?",
    ],
    Intent.JOB_FINDER: [
        "코딩으로 사람들 돕는 일 하고 싶어", "그림 그리는 거 좋아하는데 어떤 직업 있어?",
        "데이터 다루는 거 좋아해 무슨 직업이 맞아?", "해킹 막는 일에 관심 있어",
        "앱 만드는 거 좋아하는데 직업 추천해줘", "하드웨어 만지는 게 재밌어",
        "수학 좋아하는데 어떤 진로가 맞을까?", "사람들이 쓰는 서비스 만들고 싶어",
        "VR 콘텐츠 만들고 싶어", "나한테 맞는 IT 직업 추천해줘", "자동차 소프트웨어 쪽 일 하고 싶어",
    ],
    Intent.JOB_INFO: [
        "백엔드 개발자는 무슨 일 해?", "데이터 분석가가 하는 일 알려줘", "보안 전문가는 어떤 직무가 필요해?",
        "게임 개발자 되려면 어떤 역량이 필요해?", "앱 개발자 하는 일이 뭐야?", "클라우드 엔지니어는 뭘 해?",
        "네트워크 엔지니어 업무 설명해줘", "프론트엔드 개발자한테 필요한 직무", "DB 관리자는 어떤 일을 해?",
        "AI 엔지니어 핵심 과목이 뭐야?",
    ],
    Intent.DUTY_INFO: [
        "데이터베이스엔지니어링 직무는 뭐 배워?", "정보보호관리 직무 설명해줘", "IT시스템관리 직무 내용 알려줘",
        "인공지능모델링 직무에서 하는 일", "NCS 응용SW엔지니어링 능력단위 알려줘", "빅데이터분석 직무 관련 과목",
        "네트워크엔지니어링 직무는 어떤 직업이랑 연결돼?", "UI/UX엔지니어링 직무 배우는 것",
        "정보기술기획 직무 설명", "보안엔지니어링 직무 능력단위",
    ],
    Intent.EXTRACURRICULAR: [
        "취업 준비에 도움 되는 비교과 프로그램", "지금 모집 중인 비교과 알려줘", "비교과 포인트 높은 프로그램 뭐 있어?",
        "인공지능 개발자한테 좋은 비교과", "개발 역량 키우는 비교과 추천", "이번 달 마감하는 비교과",
        "의사소통 능력 기르는 비교과 있어?", "SW 개발자 준비하면서 참여할 만한 프로그램", "비교과 뭐 들으면 좋아?",
        "리더십 키우는 학교 프로그램",
    ],
    Intent.SCHOOL_INFO: [
        "졸업 요건이 뭐야?", "전과 신청은 언제 해?", "장학금 기준 알려줘", "계절학기 몇 학점까지 들을 수 있어?",
        "부전공 하려면 어떻게 해?", "수강신청 기간 언제야?", "재수강 규정 알려줘", "학점 포기 제도 있어?",
        "조기졸업 조건이 뭐야?", "교환학생 신청 방법", "전공 필수 학점 몇 학점이야?",
    ],
    Intent.KNOWLEDGE: [
        "머신러닝이랑 딥러닝 차이가 뭐야?", "클라우드 컴퓨팅이 뭐야?", "REST API가 뭐야?",
        "개발자 취업 준비 어떻게 해?", "SI랑 SM 차이 알려줘", "포트폴리오 어떻게 만들어?",
        "요즘 IT 업계 트렌드 알려줘", "코딩테스트 준비 방법", "풀스택이 뭐야?", "DevOps가 뭐야?",
        "대학원 가는 게 좋아 취업이 좋아?",
    ],
}


# 2단계 LLM 판정에게 보여 줄 종류 설명 (intent.py 프롬프트와 같은 뜻)
INTENT_DESC = {
    Intent.SEMESTER_COURSES: "어떤 직업을 목표로 특정 학년·학기에 들을 과목",
    Intent.ROADMAP: "어떤 직업의 전체 로드맵, 4년 수강 계획",
    Intent.TRACK_COURSES: "특정 트랙의 과목",
    Intent.COURSE_INFO: "특정 과목 정보 (언제 듣는지, 학점, 선수 과목, 내용)",
    Intent.JOB_FINDER: "하고 싶은 일·관심사에 맞는 직업 찾기",
    Intent.JOB_INFO: "특정 직업이 하는 일, 필요한 직무·역량",
    Intent.DUTY_INFO: "NCS 직무(세분류)의 내용, 배우는 것, 관련 과목·직업",
    Intent.EXTRACURRICULAR: "비교과 프로그램 추천·찾기 (직업에 도움 되는 것, 신청 가능한 것, 포인트)",
    Intent.SCHOOL_INFO: "학교 제도·규정 (졸업 학점, 복수전공, 휴학, 장학금 등)",
    Intent.KNOWLEDGE: "그 밖의 개념·비교·진로 설명",
}


@dataclass(frozen=True)
class Vote:
    """임베딩 분류 결과"""
    intent: Intent
    score: float        # 1등 종류 점수
    gap: float          # 1등 - 2등


def _unit(m: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(m, axis=-1, keepdims=True)
    return m / np.where(norm == 0, 1, norm)


def _literal_course(question: str, courses: EntityResolver | None) -> str | None:
    """질문에 과목 이름이 글자 그대로 있으면 그 이름 (오타 보정 없음)
    - 이름 찾기 규칙으로 하나로 정해지면 그것
    - 아니면 질문 안에 들어 있는 가장 긴 과목 이름 (MIN_COURSE_KEY자 이상, 가장 긴 것이 하나일 때만)
      예: "데이터마이닝 몇 학점짜리야" → 데이터마이닝 (질문이 길어도 찾음)
    """
    if courses is None:
        return None
    m = courses.match(question, fuzzy=False)
    if m.kind == "one":
        return m.names[0]
    key = name_key(question)
    found = [n for n in courses.names if len(name_key(n)) >= MIN_COURSE_KEY and name_key(n) in key]
    if not found:
        return None
    longest = max(len(name_key(n)) for n in found)
    top = {name_key(n) for n in found if len(name_key(n)) == longest}
    return next(n for n in found if len(name_key(n)) == longest) if len(top) == 1 else None


def _fills(intent: Intent, q: SearchQuery, course: str | None) -> bool:
    """이 종류로 처리하는 데 필요한 값이 질문에 있나"""
    named = any((q.job, q.track, q.course, q.duty))
    if intent is Intent.SEMESTER_COURSES:
        return bool(q.job) and q.year is not None
    if intent in (Intent.ROADMAP, Intent.JOB_INFO):
        return bool(q.job)
    if intent is Intent.TRACK_COURSES:
        return bool(q.track)
    if intent is Intent.COURSE_INFO:
        return bool(q.course or course)
    if intent is Intent.DUTY_INFO:
        return bool(q.duty)
    if intent in (Intent.JOB_FINDER, Intent.SCHOOL_INFO):
        return not named
    return True                                                # knowledge: 필요한 값 없음


class IntentJudge:
    """2단계 LLM 판정: 두 후보(A: LLM 종류, B: 임베딩 종류) 중 하나를 고름 (LLM 1번)"""

    PROMPT = (
        "한성대학교 학생의 진로·수강 질문이 어떤 종류인지, 두 후보 중 하나를 고른다.\n"
        "- 반드시 A 또는 B 중 하나만 고를 것\n"
        "- 질문에 나온 값(과목 이름, 직업 이름 등)이 어느 후보와 맞는지를 가장 중요하게 볼 것\n"
        "- 확실한 근거가 없으면 A를 고를 것\n\n"
        "질문: {question}\n"
        "후보 A (질문 이해 결과): {a} — {a_desc} / 이 종류에 필요한 값: {a_fill}\n"
        "후보 B (예시 질문과 비교한 결과, 비슷한 정도 {score:.2f}): {b} — {b_desc} / 이 종류에 필요한 값: {b_fill}\n"
        "질문에서 뽑힌 값: {slots}\n"
        "질문에 글자 그대로 있는 과목 이름: {course}\n"
        '형식: {{"choice": "A", "reason": "한 줄"}}'
    )

    def __init__(self, llm: LLM):
        self._llm = llm

    def choose(self, query: SearchQuery, vote: Vote, course: str | None) -> Intent | None:
        """고른 종류 (실패하면 None)"""
        slots = {k: getattr(query, k) for k in ("job", "year", "term", "track", "course", "duty") if getattr(query, k)}
        has = lambda i: "있음" if _fills(i, query, course) else "없음"
        try:
            r = self._llm.chat_json(self.PROMPT.format(
                question=query.question, a=query.intent.value, a_desc=INTENT_DESC[query.intent], a_fill=has(query.intent),
                b=vote.intent.value, b_desc=INTENT_DESC[vote.intent], b_fill=has(vote.intent), score=vote.score,
                slots=slots or "없음", course=course or "없음"))
        except Exception as e:
            logger.warning("    [검색] 종류 판정(LLM) 실패 → LLM 결과 그대로 (%s)", e)
            return None
        choice = str(r.get("choice", "")).strip().upper()
        logger.info("    [검색] 종류 판정(LLM): %s (%s)", choice or "?", r.get("reason", ""))
        return {"A": query.intent, "B": vote.intent}.get(choice)


def _switch(query: SearchQuery, intent: Intent, course: str | None) -> SearchQuery:
    if intent is Intent.COURSE_INFO and not query.course:
        query = replace(query, course=course)
    return replace(query, intent=intent)


def decide(query: SearchQuery, vote: Vote | None, courses: EntityResolver | None = None,
           judge: IntentJudge | None = None) -> tuple[SearchQuery, str]:
    """(최종 질문, 이유) — 이유는 로그용"""
    # 1단계: 코드로 바로 정함
    if vote is None:
        return query, "임베딩 결과 없음"
    if vote.intent is query.intent:
        return query, "일치"
    if query.follow_up:
        return query, "이어지는 말"
    if vote.score < MIN_SCORE or vote.gap < MIN_GAP:
        return query, "임베딩 확신 낮음"
    course = _literal_course(query.question, courses)
    # 2단계: LLM 판정 (둘 중 하나)
    if judge is not None:
        picked = judge.choose(query, vote, course)
        if picked is None or picked is query.intent:
            return query, "LLM 판정: 그대로"
        return _switch(query, picked, course), "LLM 판정: 바꿈"
    # 판정기가 없으면 코드 규칙으로
    if query.intent in TRUSTED_OPEN or (query.intent in SLOT_INTENTS and _fills(query.intent, query, course)):
        return query, "LLM 종류가 앞뒤 맞음"
    if query.intent is Intent.KNOWLEDGE and any(w in query.question for w in COMPARE_WORDS):
        return query, "비교·이유 질문"
    if not _fills(vote.intent, query, course):
        return query, "임베딩 종류에 필요한 값 없음"
    return _switch(query, vote.intent, course), "바꿈"


class IntentChecker:
    """임베딩 분류기 + 판정. start()로 LLM과 동시에 시작하고 check()로 합침"""

    def __init__(self, embedder: Embedder, courses: EntityResolver | None = None,
                 examples: dict[Intent, list[str]] | None = None, judge: IntentJudge | None = None):
        self._embedder = embedder
        self._courses = courses
        self._judge = judge
        self._examples = examples or INTENT_EXAMPLES
        self._intents: list[Intent] = list(self._examples)
        self._masks: list[np.ndarray] = []
        self._vecs: np.ndarray | None = None
        self._broken = False
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(2, thread_name_prefix="intent-check")

    def _ready(self) -> bool:
        """예시 질문 임베딩 (처음 한 번만, 실패하면 이 기능만 끔)"""
        if self._vecs is not None or self._broken:
            return self._vecs is not None
        with self._lock:
            if self._vecs is None and not self._broken:
                try:
                    labels = [i for i, qs in self._examples.items() for _ in qs]
                    texts = [q for qs in self._examples.values() for q in qs]
                    vecs = _unit(np.asarray(self._embedder.embed(texts), dtype=np.float32))
                    self._masks = [np.array([lab is i for lab in labels]) for i in self._intents]
                    self._vecs = vecs
                except Exception as e:
                    self._broken = True
                    logger.warning("    [검색] 종류 확인용 예시 임베딩 실패 → 종류 확인 끔 (%s)", e)
        return self._vecs is not None

    def classify(self, question: str) -> Vote | None:
        if not self._ready():
            return None
        try:
            q = _unit(np.asarray(self._embedder.embed([question])[0], dtype=np.float32))
        except Exception as e:
            logger.warning("    [검색] 종류 확인 임베딩 실패 → LLM 결과 그대로 (%s)", e)
            return None
        sims = self._vecs @ q
        scores = [float(np.sort(sims[m])[::-1][:TOP_K].mean()) for m in self._masks]
        order = np.argsort(scores)[::-1]
        best, second = scores[order[0]], scores[order[1]] if len(order) > 1 else 0.0
        return Vote(self._intents[order[0]], best, best - second)

    def start(self, question: str) -> Future:
        return self._pool.submit(self.classify, question)

    def check(self, query: SearchQuery, pending: Future) -> SearchQuery:
        try:
            vote = pending.result(timeout=WAIT_SEC)
        except Exception as e:                                  # 시간 초과 등 → LLM 결과 그대로
            logger.warning("    [검색] 종류 확인 건너뜀 (%s)", e)
            return query
        fixed, why = decide(query, vote, self._courses, self._judge)
        if vote is not None and vote.intent is not query.intent:
            logger.info("    [검색] 종류 확인: LLM %s / 임베딩 %s (%.2f, 차이 %.2f) → %s (%s)",
                        query.intent.value, vote.intent.value, vote.score, vote.gap, fixed.intent.value, why)
        return fixed
