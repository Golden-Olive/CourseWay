"""API 응답 형태 (Pydantic) — GET /fields (직업 선택 화면)"""
from pydantic import BaseModel


class FieldJob(BaseModel):
    code: str              # 직업 코드 (예: "NG0166")
    name: str


class FieldResponse(BaseModel):
    id: int
    slug: str              # NCS 대분류 코드 (예: "20") — 프론트가 색·아이콘을 매핑할 때 씀
    name: str
    description: str | None
    jobs: list[FieldJob]
