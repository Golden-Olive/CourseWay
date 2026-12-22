"""직무분석 API 엔드포인트

POST /students/job-analysis : 본문 {"studentId": "2471256"} 로 학번을 받으면 그 학생의 역량과 추천 기업을 돌려줌
  - 학번·인증 규칙은 POST /students/courses와 같음
    (Authorization: Bearer 토큰 필수, 본인 학번만 403, 본문으로 받음, 숫자나 빈 문자열이면 422, 없는 학번은 404)
  - 충족률은 계산하지 않음 (프론트가 역량 수준과 요구 수준으로 계산)
"""
from fastapi import APIRouter, Depends, HTTPException

from app.domain.models import CompanyMatch, JobAnalysis
from app.repositories.job_analysis_repository import JobAnalysisRepository
from ..deps import ensure_own, get_current_student_id, get_job_analysis_repository
from ..schemas.job_analysis import (
    CommonCompetencyOut,
    CompanyOut,
    CompetencyOut,
    JobAnalysisRequest,
    JobAnalysisResponse,
    ProfileOut,
    RecommendedCourseOut,
    RequirementOut,
)

router = APIRouter(prefix="/students", tags=["job-analysis"])


# ======================================================================
# 학번 → 직무분석 (적재한 JSON 순서 유지)
#   POST /students/job-analysis   본문: {"studentId": "2471256"}
# ======================================================================
@router.post("/job-analysis", response_model=JobAnalysisResponse)
def get_job_analysis(body: JobAnalysisRequest, current_id: str = Depends(get_current_student_id),
                     repo: JobAnalysisRepository = Depends(get_job_analysis_repository)):
    ensure_own(body.studentId, current_id)
    analysis = repo.get_job_analysis(body.studentId)
    if analysis is None:
        raise HTTPException(status_code=404, detail=f"직무분석 데이터를 찾을 수 없습니다: {body.studentId}")
    return _to_response(analysis)


# ======================================================================
# 도메인 → 응답 변환
# ======================================================================
def _to_response(a: JobAnalysis) -> JobAnalysisResponse:
    return JobAnalysisResponse(
        studentId=a.student_id,
        profile=ProfileOut(name=a.name, status=a.status, majors=list(a.majors), summary=a.summary),
        competencies=[
            CompetencyOut(id=c.id, ncsCode=c.ncs_code, name=c.name, level=c.level, grid=c.grid,
                          evidenceCourses=list(c.evidence_courses))
            for c in a.competencies
        ],
        commonCompetencies=[
            CommonCompetencyOut(id=c.id, name=c.name, level=c.level, evidence=c.evidence) for c in a.common_competencies
        ],
        ownedCertificates=list(a.owned_certificates),
        companies=[_to_company(c) for c in a.companies],
    )


def _to_company(c: CompanyMatch) -> CompanyOut:
    return CompanyOut(
        id=c.id, name=c.name, role=c.role, industry=c.industry, website=c.website, description=c.description,
        pick=c.pick, certificates=list(c.certificates), advice=c.advice,
        requirements=[RequirementOut(id=r.id, required=r.required) for r in c.requirements],
        recommendedCourses=[RecommendedCourseOut(code=r.code, name=r.name, semester=r.semester) for r in c.recommended_courses],
        nextSteps=list(c.next_steps),
    )
