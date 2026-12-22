"""직업별 필요한 직무 API 엔드포인트 (진로로드맵 옆에 보여 줄 직무 목록)

- 데이터는 배치가 [A] 직무 찾기 직후 저장한 job_duties를 읽음 (로드맵과 같은 저장소 get_repository)
- 계산·AI 호출 없이 DB에서 SELECT만 함
- 로드맵 API(routers/roadmap.py)와 같은 /roadmap 주소 아래에 두지만 파일은 따로 둠 (로드맵 코드를 건드리지 않음)
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.repositories.roadmap_repository import RoadmapRepository
from ..deps import get_repository
from ..schemas.job_duties import JobDutiesResponse, RequiredDutyOut

router = APIRouter(prefix="/roadmap", tags=["roadmap"])


# ======================================================================
# 화면 1 옆: 선택한 직업에 필요한 직무
#   GET /roadmap/duties?job=SW 개발자
#   - 있는 직업 → 200 + 직무 목록 (배치가 찾은 순서 sort_order, 아직 분석 전이면 빈 목록)
#   - 없는 직업 → 404
# ======================================================================
@router.get("/duties", response_model=JobDutiesResponse, responses={404: {"description": "없는 직업"}})
def get_job_duties(
    job: str = Query(..., description="직업 이름"),
    repo: RoadmapRepository = Depends(get_repository),
):
    found = repo.find_job(job)
    if found is None:
        raise HTTPException(status_code=404, detail=f"직업을 찾을 수 없습니다: {job}")
    return JobDutiesResponse(job=job, duties=[RequiredDutyOut(code=d.id, name=d.name, relevance=d.relevance)
                                              for d in repo.list_job_duties(found.id)])
