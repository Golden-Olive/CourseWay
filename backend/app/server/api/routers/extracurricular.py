"""비교과 추천 API

GET /extracurricular?job=인공지능 개발자   (+ 로그인했으면 Authorization: Bearer <토큰>)
- 직업에 맞는 직업공통능력 영역(최대 3개) + 영역별 비교과 프로그램(최대 15개)
- 로그인 토큰이 있으면 그 학생의 이수 완료(done)와 취득 점수(total)를 채움 (DB users + user_programs)
  * 학번은 주소로 받지 않음 (다른 학생 것을 볼 수 없게 토큰의 학번만 씀)
  * 토큰이 없으면 손님 (done 전부 false, total 0), 토큰이 틀리거나 만료됐으면 401
- 사전 저장(python -m app.competency.build)을 안 했으면 그때 필요한 것만 AI로 계산하고 저장
  (처음 한 번만 몇 초~수십 초, 비교과 매칭이 하나도 없으면 전체 매칭을 한 번 함)
- 404: 없는 직업·학생(토큰의 학번이 DB에 없음), 503: DB가 없거나 서비스를 만들 수 없음
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from app.competency.service import ExtracurricularService, StudentNotFound
from app.competency.term import student_term, term_text
from app.repositories.roadmap_repository import RoadmapRepository

from ..deps import get_extracurricular_service, get_optional_student_id, get_repository
from ..schemas.extracurricular import AbilityOut, DoneProgramOut, ExtracurricularResponse, ProgramOut, StudentTermOut

router = APIRouter(tags=["extracurricular"])

KST = timedelta(hours=9)       # DB의 프로그램 시간은 UTC (한국 시간 -9시간)


def kst_text(value: datetime | None) -> str | None:
    return (value + KST).strftime("%Y-%m-%dT%H:%M") if value else None


def term_fields(title: str, admission_year: int | None) -> dict:
    """제목 앞 [YYYY-N학기] → term, studentTerm 응답 값"""
    st = student_term(title, admission_year)
    return {"term": term_text(title),
            "studentTerm": StudentTermOut(year=st.year, semester=st.semester, label=st.label) if st else None}


@router.get("/extracurricular", response_model=ExtracurricularResponse)
def get_extracurricular(
    job: str = Query(..., description="직업 이름"),
    student_id: str | None = Depends(get_optional_student_id),
    repo: RoadmapRepository = Depends(get_repository),
    service: ExtracurricularService = Depends(get_extracurricular_service),
):
    job_obj = repo.find_job(job)
    if job_obj is None:
        raise HTTPException(status_code=404, detail=f"직업을 찾을 수 없습니다: {job}")
    try:
        result = service.recommend(job_obj, student_id)
    except StudentNotFound:
        raise HTTPException(status_code=404, detail="학생 정보를 찾을 수 없습니다")
    return ExtracurricularResponse(
        job=result.job, total=result.total, goal=result.goal, doneCount=result.done_count,
        donePrograms=[DoneProgramOut(id=d.id, title=d.title, point=d.point, end=d.end.isoformat() if d.end else None,
                                     type=d.type, summary=d.summary, runStart=kst_text(d.run_start), runEnd=kst_text(d.run_end),
                                     **term_fields(d.title, result.admission_year))
                      for d in result.done_programs],
        abilities=[AbilityOut(
            id=a.area_code, name=a.area_name, score=round(a.score, 4), competency=a.competency, reason=a.reason,
            programs=[ProgramOut(
                id=p.id, title=p.title, point=p.point, done=p.id in result.done_ids, type=p.category,
                summary=p.summary, applyEnd=kst_text(p.apply_end), runStart=kst_text(p.run_start),
                runEnd=kst_text(p.run_end), url=p.url, score=score, **term_fields(p.title, result.admission_year),
            ) for p, score in a.programs],
        ) for a in result.abilities],
    )
