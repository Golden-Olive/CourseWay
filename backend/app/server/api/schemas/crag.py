"""CRAG API 응답 형태"""
from pydantic import BaseModel


class EvidenceOut(BaseModel):
    source: str                   # graph / web
    content: str
    url: str
    score: float | None           # 그래프 근거는 평가 점수, 웹 근거는 null


class CragResponse(BaseModel):
    question: str
    action: str                   # CORRECT / AMBIGUOUS / INCORRECT
    web_query: str | None
    documents: list[EvidenceOut]
    answer: str
