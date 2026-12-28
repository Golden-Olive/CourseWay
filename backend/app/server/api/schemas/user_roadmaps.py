"""API 요청·응답 형태 (Pydantic) — /students/me/roadmaps (필드 이름은 학생 API처럼 camelCase)"""
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StrictStr

CourseCode = Annotated[StrictStr, Field(min_length=1, max_length=20)]


class UserRoadmapOut(BaseModel):
    hash: str                            # 로드맵 해시 (직업 + 트랙 세트, 유저가 달라도 같은 로드맵이면 같은 값)
    job: str                             # 직업 이름  ┐ GET /sangsang/roadmap에 그대로 보내면
    set: str                             # 트랙 세트  ┘ 이 로드맵을 다시 받음
    selectedCourses: list[str] | None    # 고른 과목의 학수번호, 고친 적 없으면 null (전체 선택)
    createdAt: datetime                  # UTC
    lastOpenedAt: datetime               # UTC


class SelectedCourseOut(BaseModel):
    code: str                            # 학수번호
    name: str | None                     # 과목 표에 없는 학수번호면 name, credits 모두 null
    credits: int | None


class SelectedCoursesResponse(BaseModel):
    hash: str
    job: str
    set: str
    courses: list[SelectedCourseOut] | None   # 저장한 순서. 고친 적 없으면 null (전체 선택), 빈 배열은 전부 해제


class SaveCoursesRequest(BaseModel):
    courses: Annotated[list[CourseCode], Field(max_length=200)] | None   # null이면 전체 선택으로 되돌림 (빈 배열은 전부 해제)
