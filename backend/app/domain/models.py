"""도메인 데이터 구조 (DB 테이블 한 행에 대응, batch와 server가 같이 사용)

용어 (DB schema.sql 기준)
- 직업 (Job)  : 화면에서 고르는 것            → DB jobs
- 직무 (Duty) : NCS 세분류                    → DB ncs_duties
- 과목 (Course): 교육과정 과목                → DB courses
"""
from dataclasses import dataclass


# ======================================================================
# 과목 (교육과정)
#   - id: 학수번호 (그래프 course_code) → DB courses.code
# ======================================================================
@dataclass(frozen=True)
class Course:
    id: str
    name: str
    semester: str            # "1-1" ~ "4-2" (모르면 빈 문자열)
    credit: int | None = None
    required: bool = False


# ======================================================================
# 직업
#   - id: 직업코드 (그래프 job_id) → DB jobs.code
# ======================================================================
@dataclass(frozen=True)
class Job:
    id: str
    name: str


# ======================================================================
# 분야 (직업 선택 화면의 큰 묶음) → DB job_fields
#   - slug: NCS 대분류 코드 (예: "20" = 정보통신)
#   - jobs : 그 분야에 속한 직업 (sort_order 순)
# ======================================================================
@dataclass(frozen=True)
class JobField:
    id: int
    slug: str
    name: str
    description: str | None
    jobs: tuple[Job, ...]


# ======================================================================
# 학생이 수강한 과목 (학생 JSON의 semesters[].courses[] 한 개)
#   - semester   : "1-1" ~ "4-2" (학년-학기)
#   - code       : 학수번호 (courses.json의 과목 코드)
#   - in_progress: 수강 중이면 True (성적 없음), 이수 완료면 False
# ======================================================================
@dataclass(frozen=True)
class TakenCourse:
    semester: str
    code: str
    name: str
    credits: int
    category: str
    in_progress: bool
    description: str = ""     # 과목 설명 (courses.description, 없으면 빈 문자열)


# ======================================================================
# 학생
#   - id     : 학번 (7자리 숫자지만 항상 문자열로 다룸, 예: "2471256")
#   - courses: 수강 과목 (JSON 순서 = 학기 순)
#   - grade, semester: 지금(다음에 들을) 학년·학기. 수강 중이면 그 학기, 다 이수했으면 다음 학기
#   - finished_all: 4학년 2학기까지 모두 이수함 (grade·semester는 4-2로 둠)
#   - department: 소속 학과 이름 (학과 없이 단과대로 입학했으면 단과대 이름)
#   - tracks: 제1·제2트랙 이름 순서대로 (학과 소속이면 비어 있음)
# ======================================================================
@dataclass(frozen=True)
class Student:
    id: str
    name: str
    courses: tuple[TakenCourse, ...]
    grade: int = 1
    semester: int = 1
    finished_all: bool = False
    department: str | None = None
    tracks: tuple[str, ...] = ()


# ======================================================================
# 직무분석 (학생의 역량 + 추천 기업)
#   - Competency.id        : 직무 역량 id (지금은 NCS 세분류 코드와 같음)
#   - level, required      : 수준 0~100
#   - grid                 : 3D 도시의 건물 위치 (행, 열)
#   - evidence_courses     : 역량의 근거가 된 과목의 학수번호
#   - CompanyRequirement.id: Competency.id 또는 CommonCompetency.id
# ======================================================================
@dataclass(frozen=True)
class Competency:
    id: str
    ncs_code: str
    name: str
    level: int
    grid: tuple[int, int]
    evidence_courses: tuple[str, ...] = ()


@dataclass(frozen=True)
class CommonCompetency:
    id: str
    name: str
    level: int
    evidence: str = ""


@dataclass(frozen=True)
class CompanyRequirement:
    id: str
    required: int


@dataclass(frozen=True)
class RecommendedCourse:
    code: str
    name: str
    semester: str            # "1-1" ~ "4-2"


@dataclass(frozen=True)
class CompanyMatch:
    id: str
    name: str
    role: str
    industry: str
    website: str
    description: str
    pick: bool               # 부기픽
    certificates: tuple[str, ...]
    advice: str
    requirements: tuple[CompanyRequirement, ...]
    recommended_courses: tuple[RecommendedCourse, ...] = ()
    next_steps: tuple[str, ...] = ()


@dataclass(frozen=True)
class JobAnalysis:
    student_id: str
    name: str
    status: str
    majors: tuple[str, ...]
    summary: str
    competencies: tuple[Competency, ...]
    common_competencies: tuple[CommonCompetency, ...]
    owned_certificates: tuple[str, ...]
    companies: tuple[CompanyMatch, ...]


# ======================================================================
# 직무 (NCS 세분류)
#   - id       : 세분류 코드 (예: "20010705") → DB ncs_duties.code
#   - relevance: 직업에서 찾았을 때의 연관 점수 0~100 (DB job_duties.relevance_score, 없으면 None)
# ======================================================================
@dataclass(frozen=True)
class Duty:
    id: str
    name: str
    relevance: float | None = None


# ======================================================================
# 직무-과목 연결 (그래프 + CRAG 결과) → DB duty_courses
#   - weight  : 기여도 0~1 = 직무에 속한 능력단위의 그래프 weight 합 (DB duty_courses.weight)
#   - ncs_unit: 직무와 과목을 이어 주는 NCS 능력단위 (DB에는 저장 안 됨)
#   - source  : "graph"(그래프 근거만) / "web"(웹 근거 섞임) (DB에는 저장 안 됨)
#   - status  : "verified"(검증됨) / "candidate"(후보, 확인 필요) (DB에는 저장 안 됨)
# ======================================================================
@dataclass(frozen=True)
class DutyCourseLink:
    duty_id: str
    course_id: str
    weight: float
    ncs_unit: str | None = None
    source: str = ""
    status: str = ""


# ======================================================================
# 로드맵에 넣을 과목 (배치가 학기를 다시 배치할 때 씀)
#   - semester_no: 교육과정 학기 1~8 (1 = 1-1, 2 = 1-2 ... 8 = 4-2), 학년 없는 과목은 None
#   - weight     : 직업의 직무들과의 기여도 중 최고값 0~1 (낮을수록 먼저 옮김)
#   - reason     : 로드맵에 들어간 이유 (직업 관련, 교양필수, 트랙 전필/전기/전선, 선수)
#   - prefer     : 학년 없는 과목을 넣을 때 먼저 찾아볼 학기 범위 (예: (5, 8) = 3~4학년)
#   - term       : 개설 학기 1(봄) / 2(가을), 두 학기 다 열리거나 모르면 None
#                  → 1이면 1-1, 2-1 ... 같은 1학기에만, 2면 2학기에만 넣을 수 있음
#   - flexible   : 아무 학기에나 넣을 수 있음 (교양필수)
#   - fixed      : semester_no에 고정, 학기 배치에서 옮기지 않음 (영어커뮤니케이션)
# ======================================================================
@dataclass(frozen=True)
class RoadmapCourse:
    course_id: str
    credit: int | None
    semester_no: int | None
    required: bool = False
    weight: float = 0.0
    reason: str = ""
    prefer: tuple[int, int] = (1, 8)
    term: int | None = None
    flexible: bool = False
    fixed: bool = False
