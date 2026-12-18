"""분야·직업 목록 API 엔드포인트 (직업 선택 화면)"""
from fastapi import APIRouter, Depends

from app.repositories.roadmap_repository import RoadmapRepository
from ..deps import get_repository
from ..schemas.fields import FieldJob, FieldResponse

router = APIRouter(prefix="/fields", tags=["fields"])


# ======================================================================
# 직업 선택 화면: 분야 목록 + 분야별 직업
#   GET /fields
#   - 분야는 job_fields, 직업은 jobs 그대로 (분석 여부와 상관없이 전부)
# ======================================================================
@router.get("", response_model=list[FieldResponse])
def get_fields(repo: RoadmapRepository = Depends(get_repository)):
    return [
        FieldResponse(
            id=f.id,
            slug=f.slug,
            name=f.name,
            description=f.description,
            jobs=[FieldJob(code=j.id, name=j.name) for j in f.jobs],
        )
        for f in repo.list_fields()
    ]
