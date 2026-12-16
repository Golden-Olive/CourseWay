"""도메인 데이터 구조 (DB 테이블 한 행에 대응)"""
from dataclasses import dataclass


# ======================================================================
# 과목 (교육과정)
# ======================================================================
@dataclass(frozen=True)
class Course:
    id: str
    name: str
    semester: str            # "1-1" ~ "4-2"
    credit: int | None = None
    required: bool = False


# ======================================================================
# 직무
# ======================================================================
@dataclass(frozen=True)
class Job:
    id: str
    name: str


# ======================================================================
# 과목-직무 연결 (그래프 쿼리 + CRAG 보완 결과)
#   - source : "graph"(그래프) / "web"(웹 보완) / "ai"(AI 추정)
#   - status : "verified"(검증됨) / "candidate"(후보)
# ======================================================================
@dataclass(frozen=True)
class CourseJobLink:
    course_id: str
    job_id: str
    ncs_unit: str | None
    relevance: float
    source: str
    status: str
