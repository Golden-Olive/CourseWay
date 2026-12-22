"""검색 데이터 구조"""
from dataclasses import dataclass, field
from enum import Enum

SEMESTER_NAMES = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]   # semester_no 1~8


# ======================================================================
# 질문 종류 (질문 이해 단계에서 LLM이 고름)
# ======================================================================
class Intent(str, Enum):
    SEMESTER_COURSES = "semester_courses"   # 직업 + 학년(학기) 추천 과목
    ROADMAP = "roadmap"                     # 직업 전체 로드맵
    TRACK_COURSES = "track_courses"         # 트랙 과목
    COURSE_INFO = "course_info"             # 과목 정보 (언제 듣는지, 선수 과목)
    JOB_FINDER = "job_finder"               # 하고 싶은 일 → 직업 추천
    JOB_INFO = "job_info"                   # 직업 정보 (하는 일, 직무, 추천 트랙, 핵심 과목)
    DUTY_INFO = "duty_info"                 # 직무(NCS 세분류) 정보 (능력단위, 관련 과목, 관련 직업)
    EXTRACURRICULAR = "extracurricular"     # 비교과 프로그램 (직업 기준 추천, 신청 가능, 포인트순)
    KNOWLEDGE = "knowledge"                 # 개념·비교·진로 설명 (CRAG)
    SCHOOL_INFO = "school_info"             # 학교 제도 (웹 검색)


# ======================================================================
# 답을 어디서 찾았나
# ======================================================================
class Route(str, Enum):
    DB = "db"
    GRAPH = "graph"            # CRAG: 지식그래프 근거만 (CORRECT)
    GRAPH_WEB = "graph_web"    # CRAG: 지식그래프 + 웹 (AMBIGUOUS)
    WEB = "web"                # 웹만 (CRAG INCORRECT, 학교 제도)
    LLM = "llm"                # 학교 자료·웹 모두 못 찾아 AI 일반 지식으로 안내 (학교 공식 정보 아님)
    NONE = "none"              # 못 찾음


# ======================================================================
# 이전 대화에서 이어받는 값
#   - 서버는 대화를 저장하지 않음: 응답의 context를 프론트가 다음 요청에 그대로 넣어 줌
# ======================================================================
@dataclass
class SearchContext:
    intent: str | None = None
    job: str | None = None
    year: int | None = None
    term: int | None = None
    track: str | None = None
    course: str | None = None
    duty: str | None = None


@dataclass
class SearchQuery:
    question: str
    intent: Intent
    job: str | None = None
    year: int | None = None        # 1~4
    term: int | None = None        # 1~2
    track: str | None = None
    course: str | None = None
    duty: str | None = None        # 직무(NCS 세분류) 이름
    interest: str | None = None    # 직업 찾기용 관심사 요약
    follow_up: bool = False        # 앞 질문에 이어지는 말인가 (understand/context.py가 최종 판단)


@dataclass
class Card:
    type: str                      # semester_courses, roadmap, roadmap_building, track_courses, course_info, job_list, job_info, duty_info, program_list, choice
    data: dict


@dataclass
class SourceRef:
    kind: str                      # db, graph, web
    title: str
    url: str = ""


# ======================================================================
# 종류별 처리 결과 (Handler가 만듦)
#   - facts         : 답변 쓰기 LLM에게 넘길 사실 (카드 요약 또는 번호 붙은 근거)
#   - allowed_names : 답변에 써도 되는 과목·트랙·직업 이름 (지어내기 검사용)
#   - evidence      : True면 근거 번호 [1]을 붙이는 방식 (CRAG, 웹)
#   - general       : True면 근거 없이 AI 일반 지식으로 답함 (마지막 단계, 앞에 안내 문장이 붙음)
#   - fixed_answer  : 정해진 답 (되묻기 등) → 있으면 답변 쓰기 LLM을 부르지 않음
#   - fallback_answer: LLM 답변이 실패하거나 검사에 걸리면 대신 쓰는 답
#   - resolved      : 이번에 확정된 값 (다음 대화로 넘김)
# ======================================================================
@dataclass
class HandlerResult:
    route: Route
    facts: str = ""
    cards: list[Card] = field(default_factory=list)
    allowed_names: set[str] = field(default_factory=set)
    sources: list[SourceRef] = field(default_factory=list)
    evidence: bool = False
    general: bool = False
    fixed_answer: str | None = None
    fallback_answer: str = ""
    follow_ups: list[str] = field(default_factory=list)
    resolved: dict = field(default_factory=dict)


@dataclass
class SearchAnswer:
    answer: str
    highlights: list[str]
    cards: list[Card]
    follow_ups: list[str]
    sources: list[SourceRef]
    route: Route
    context: SearchContext
    timings: dict[str, int]        # 단계별 걸린 시간 (ms)
    inherited: dict = field(default_factory=dict)   # 앞 질문에서 이어받은 값 (화면에 "앞 질문의 ○○ 기준"으로 알려 줌)
