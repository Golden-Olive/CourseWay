"""직업별 필요한 직무 API 응답 형태 (Pydantic)"""
from pydantic import BaseModel


# ======================================================================
# GET /roadmap/duties?job=...  (진로로드맵 옆에 '이 직업에 필요한 직무' 보여 주기)
# ======================================================================
class RequiredDutyOut(BaseModel):
    code: str                       # NCS 세분류 코드
    name: str                       # NCS 세분류명 (화면에 보여 줄 직무 이름)
    relevance: float | None = None  # 직업과의 연관 점수 0~100 (DB job_duties.relevance_score, 없으면 null)


class JobDutiesResponse(BaseModel):
    job: str                          # 요청한 직업 이름
    duties: list[RequiredDutyOut]     # 배치가 찾은 순서 (job_duties.sort_order). 아직 분석 전이면 빈 목록
