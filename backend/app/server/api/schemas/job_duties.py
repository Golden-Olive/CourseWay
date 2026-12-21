"""직업별 필요한 직무 API 응답 형태 (Pydantic)"""
from pydantic import BaseModel


# ======================================================================
# GET /roadmap/duties?job=...  (진로로드맵 옆에 '이 직업에 필요한 직무' 보여 주기)
# ======================================================================
class RequiredDutyOut(BaseModel):
    code: str             # NCS 세분류 코드
    name: str             # NCS 세분류명 (화면에 보여 줄 직무 이름)
    title_count: int      # 이 직업으로 묶인 NCS 직책 수 (많을수록 대표 직무, 이 순서로 정렬됨)


class JobDutiesResponse(BaseModel):
    job: str                          # 요청한 직업 이름
    duties: list[RequiredDutyOut]     # 대표 직무 순서. 아직 저장 전이면 빈 목록
