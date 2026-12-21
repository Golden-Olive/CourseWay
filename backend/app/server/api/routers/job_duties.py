"""직업별 필요한 직무 API 엔드포인트 (진로로드맵 옆에 보여 줄 직무 목록)

- 데이터는 배치가 미리 저장해 둔 것만 읽음 (python -m app.run_pipeline --only duties --save-duties)
- 계산·AI 호출 없이 DB에서 SELECT만 함
- 로드맵 API(routers/roadmap.py)와 같은 /roadmap 주소 아래에 두지만 파일은 따로 둠 (로드맵 코드를 건드리지 않음)
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.repositories.job_required_duty_repository import JobRequiredDutyRepository
from ..deps import get_job_required_duty_repository
from ..schemas.job_duties import JobDutiesResponse, RequiredDutyOut

router = APIRouter(prefix="/roadmap", tags=["roadmap"])


# ======================================================================
# 화면 1 옆: 선택한 직업에 필요한 직무
#   GET /roadmap/duties?job=SW 개발자
#   - 있는 직업 → 200 + 직무 목록 (대표 직무 순서, 아직 저장 전이면 빈 목록)
#   - 없는 직업 → 404
# ======================================================================
@router.get("/duties", response_model=JobDutiesResponse, responses={404: {"description": "없는 직업"}})
def get_job_duties(
    job: str = Query(..., description="직업 이름"),
    repo: JobRequiredDutyRepository = Depends(get_job_required_duty_repository),
):
    code = repo.job_code_by_name(job)
    if code is None:
        raise HTTPException(status_code=404, detail=f"직업을 찾을 수 없습니다: {job}")
    duties = repo.list_for_job(code)
    return JobDutiesResponse(job=job, duties=[RequiredDutyOut(code=d.code, name=d.name, title_count=d.title_count)
                                              for d in duties])
