"""API 응답 형태 (Pydantic) — 프론트에 내려가는 JSON 구조"""
from typing import Literal

from pydantic import BaseModel, Field, StrictStr

Relevance = Literal["high", "mid", "low", "none"]


# ======================================================================
# API 1: GET /roadmap?job=...  (직업 선택 → 전체 학기 로드맵)
#        POST /roadmap         (로그인: 들은 학기는 학생 데이터, 남은 학기는 DB 로드맵)
# ======================================================================
class KindOut(BaseModel):
    track: int | None             # 직업 추천 트랙 번호 (0=1트랙, 1=2트랙). 교양이거나 추천 트랙 밖이면 null
    type: str                     # 이수구분 (courses.json의 isugubun: 전필, 전기, 전선, 교필, 선필교, 일교, 일선)


class StudentRoadmapRequest(BaseModel):
    studentId: StrictStr = Field(min_length=1)   # 학번 (POST /students/courses와 같은 규칙)
    job: StrictStr = Field(min_length=1)         # 직업 이름


class CourseSummary(BaseModel):
    id: str
    name: str
    credit: int | None
    required: bool
    relevance: Relevance          # 선택한 직업(의 직무들)과의 관련도 (화면 강조용)
    kinds: list[KindOut] = []     # 이수구분 (추천 트랙마다, courses.json 기준)
    description: str = ""         # 과목 설명 (강의계획서 개요 전체)
    category: str | None = None   # 학생 데이터의 이수구분 (학생이 들은 과목만)
    in_progress: bool = False     # 학생이 지금 수강 중인 과목이면 true


class SemesterRoadmap(BaseModel):
    semester: str
    credits: int | None           # 학점 정보가 전부 있을 때만 합계
    courses: list[CourseSummary]
    taken: bool = False           # 학생이 들은(듣는 중인) 학기면 true


class NcsCoverage(BaseModel):
    covered: int
    total: int
    duties: list[str]             # 관련 과목이 있는 직무 (NCS 세분류)
    missing: list[str]            # 관련 과목이 아직 없는 직무


class RoadmapResponse(BaseModel):
    job: str
    tracks: list[str] = []        # 직업 추천 트랙 이름 (job_track_matches 1위 트랙 세트)
    semesters: list[SemesterRoadmap]
    ncs_coverage: NcsCoverage
    tracks: list[str] = []        # 직업 추천 트랙 (DB job_track_matches 1위 트랙 세트)


# ======================================================================
# API 2: GET /roadmap/semester?job=...&semester=...  (학기 선택 → 과목별 직무)
# ======================================================================
class DutyLinkOut(BaseModel):
    name: str                     # 직무 (NCS 세분류) 이름
    selected: bool                # 화면 1에서 고른 직업의 직무인지
    ncs_unit: str | None
    relevance: float              # 기여도 0~1 (DB duty_courses.weight)
    source: str                   # graph / web / ai
    status: str                   # verified / candidate


class CourseDetail(BaseModel):
    id: str
    name: str
    credit: int | None
    required: bool
    ncs_units: list[str]
    duties: list[DutyLinkOut]


class SemesterDetailResponse(BaseModel):
    job: str
    semester: str
    courses: list[CourseDetail]


# ======================================================================
# 분석 상태 (DB에 없는 직업을 선택했을 때 202로 반환)
#   GET /roadmap → 202, GET /roadmap/status
# ======================================================================
class BuildStatusResponse(BaseModel):
    job: str
    status: Literal["ready", "processing", "failed", "not_started"]
    detail: str
