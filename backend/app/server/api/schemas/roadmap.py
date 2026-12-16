"""API 응답 형태 (Pydantic) — 프론트에 내려가는 JSON 구조"""
from typing import Literal

from pydantic import BaseModel

Relevance = Literal["high", "mid", "low", "none"]


# ======================================================================
# API 1: GET /roadmap?job=...  (직업 선택 → 전체 학기 로드맵)
# ======================================================================
class CourseSummary(BaseModel):
    id: str
    name: str
    credit: int | None
    required: bool
    relevance: Relevance          # 선택한 직무와의 관련도 (화면 강조용)


class SemesterRoadmap(BaseModel):
    semester: str
    credits: int | None           # 학점 정보가 전부 있을 때만 합계
    courses: list[CourseSummary]


class NcsCoverage(BaseModel):
    covered: int
    total: int
    units: list[str]              # 로드맵 과목으로 커버되는 능력단위
    missing: list[str]            # 아직 커버 안 되는 능력단위


class RoadmapResponse(BaseModel):
    job: str
    semesters: list[SemesterRoadmap]
    ncs_coverage: NcsCoverage


# ======================================================================
# API 2: GET /roadmap/semester?job=...&semester=...  (학기 선택 → 과목별 직무)
# ======================================================================
class JobLinkOut(BaseModel):
    name: str
    selected: bool                # 화면 1에서 고른 직무인지
    ncs_unit: str | None
    relevance: float
    source: str                   # graph / web / ai
    status: str                   # verified / candidate


class CourseDetail(BaseModel):
    id: str
    name: str
    credit: int | None
    required: bool
    ncs_units: list[str]
    jobs: list[JobLinkOut]


class SemesterDetailResponse(BaseModel):
    job: str
    semester: str
    courses: list[CourseDetail]


# ======================================================================
# 분석 상태 (DB에 없는 직무를 선택했을 때 202로 반환)
#   GET /roadmap → 202, GET /roadmap/status
# ======================================================================
class BuildStatusResponse(BaseModel):
    job: str
    status: Literal["ready", "processing", "failed", "not_started"]
    detail: str
