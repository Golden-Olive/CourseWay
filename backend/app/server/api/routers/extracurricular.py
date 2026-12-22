"""비교과 추천 API

GET /extracurricular?job=인공지능 개발자&studentId=2471256
- 직업에 맞는 직업공통능력 영역(최대 3개) + 영역별 비교과 프로그램(최대 15개)
- studentId가 있으면 이수 완료(done)와 취득 점수(total)를 채움 (학생 가짜 데이터 기준)
- 사전 저장(python -m app.competency.build)을 안 했으면 그때 필요한 것만 AI로 계산하고 저장
  (처음 한 번만 몇 초~수십 초, 비교과 매칭이 하나도 없으면 전체 매칭을 한 번 함)
- 404: 없는 직업·학생, 503: DB가 없거나 서비스를 만들 수 없음
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from app.competency.service import ExtracurricularService, StudentNotFound
from app.repositories.roadmap_repository import RoadmapRepository

from ..deps import get_extracurricular_service, get_repository
from ..schemas.extracurricular import AbilityOut, ExtracurricularResponse, ProgramOut

router = APIRouter(tags=["extracurricular"])

KST = timedelta(hours=9)       # DB의 프로그램 시간은 UTC (한국 시간 -9시간)


def kst_text(value: datetime | None) -> str | None:
    return (value + KST).strftime("%Y-%m-%dT%H:%M") if value else None


@router.get("/extracurricular", response_model=ExtracurricularResponse)
def get_extracurricular(
    job: str = Query(..., description="직업 이름"),
    studentId: str | None = Query(None, description="학번 (있으면 이수 완료·취득 점수 표시)"),
    repo: RoadmapRepository = Depends(get_repository),
    service: ExtracurricularService = Depends(get_extracurricular_service),
):
    job_obj = repo.find_job(job)
    if job_obj is None:
        raise HTTPException(status_code=404, detail=f"직업을 찾을 수 없습니다: {job}")
    try:
        result = service.recommend(job_obj, studentId)
    except StudentNotFound:
        raise HTTPException(status_code=404, detail=f"학생을 찾을 수 없습니다: {studentId}")
    return ExtracurricularResponse(
        job=result.job, total=result.total, goal=result.goal,
        abilities=[AbilityOut(
            id=a.area_code, name=a.area_name, score=round(a.score, 4), competency=a.competency, reason=a.reason,
            programs=[ProgramOut(
                id=p.id, title=p.title, point=p.point, done=p.id in result.done_ids, type=p.category,
                summary=p.summary, applyEnd=kst_text(p.apply_end), runStart=kst_text(p.run_start),
                runEnd=kst_text(p.run_end), url=p.url, score=score,
            ) for p, score in a.programs],
        ) for a in result.abilities],
    )
