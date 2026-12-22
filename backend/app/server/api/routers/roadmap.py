"""로드맵 API 엔드포인트"""
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse

from app.domain.models import Student
from app.repositories.roadmap_repository import RoadmapRepository
from app.repositories.student_repository import StudentRepository
from ...services.build_service import RoadmapBuildService
from ...services.roadmap_service import NotFoundError, RoadmapService
from ..deps import (
    ensure_own, get_build_service, get_current_student_id, get_repository, get_sangsang_maker, get_service,
    get_student_repository,
)
from ..schemas.roadmap import BuildStatusResponse, RoadmapResponse, SemesterDetailResponse, StudentRoadmapRequest

logger = logging.getLogger(__name__)

STATUS_DETAIL = {
    "ready": "분석이 끝났습니다.",
    "processing": "분석 중입니다. 잠시 후 다시 요청하세요.",
    "failed": "분석에 실패했습니다. 다시 요청하면 다시 시도합니다.",
    "not_started": "아직 분석하지 않은 직업입니다.",
}

router = APIRouter(prefix="/roadmap", tags=["roadmap"])


# ======================================================================
# 화면 1: 직업 선택 → 전체 학기 로드맵
#   GET /roadmap?job=백엔드 개발자
#   - 분석된 직업(DB에 있음) → 200 + 로드맵
#   - 분석 안 된 직업(DB에 없음) → 뒤에서 분석 시작 + 202 "분석 중"
#     (화면은 /roadmap/status로 확인하다가 ready가 되면 다시 요청)
#   - 로드맵 = 1위 트랙 세트 로드맵. 미리 만들지 않으므로 이 요청이 처음이면 그때 만들고 저장 (상상로드 서비스)
#     (새 화면은 /sangsang/roadmap으로 세트를 골라서 요청)
# ======================================================================
@router.get(
    "",
    response_model=RoadmapResponse,
    responses={202: {"model": BuildStatusResponse, "description": "분석 중"}},
)
def get_roadmap(
    background_tasks: BackgroundTasks,
    job: str = Query(..., description="직업 이름"),
    service: RoadmapService = Depends(get_service),
    repo: RoadmapRepository = Depends(get_repository),
    builds: RoadmapBuildService = Depends(get_build_service),
    sangsang=Depends(get_sangsang_maker),
):
    return _roadmap_or_status(job, None, background_tasks, service, repo, builds, sangsang)


# ======================================================================
# 화면 1 (로그인): 들은 학기는 학생 데이터 그대로, 남은 학기는 DB 로드맵
#   POST /roadmap   본문: {"studentId": "2471256", "job": "로봇 개발자"}
#   - 학번은 주소와 로그에 남기지 않음 (POST /students/courses와 같은 규칙)
#   - Authorization: Bearer 토큰 필수 (없으면 401), 본문 학번이 본인이 아니면 403
#   - 없는 학번이면 분석을 시작하지 않고 404
# ======================================================================
@router.post(
    "",
    response_model=RoadmapResponse,
    responses={202: {"model": BuildStatusResponse, "description": "분석 중"}},
)
def get_student_roadmap(
    body: StudentRoadmapRequest,
    background_tasks: BackgroundTasks,
    current_id: str = Depends(get_current_student_id),
    students: StudentRepository = Depends(get_student_repository),
    service: RoadmapService = Depends(get_service),
    repo: RoadmapRepository = Depends(get_repository),
    builds: RoadmapBuildService = Depends(get_build_service),
    sangsang=Depends(get_sangsang_maker),
):
    ensure_own(body.studentId, current_id)
    student = students.get_student(body.studentId)
    if student is None:
        raise HTTPException(status_code=404, detail=f"학생을 찾을 수 없습니다: {body.studentId}")
    return _roadmap_or_status(body.job, student, background_tasks, service, repo, builds, sangsang)


# ----------------------------------------------------------------------
# 분석된 직업이면 로드맵, 아니면 분석을 시작하고 202 (GET, POST가 같이 씀)
# ----------------------------------------------------------------------
def _roadmap_or_status(
    job: str,
    student: Student | None,
    background_tasks: BackgroundTasks,
    service: RoadmapService,
    repo: RoadmapRepository,
    builds: RoadmapBuildService,
    sangsang=None,
):
    job_obj = repo.find_job(job)
    if job_obj is None:
        raise HTTPException(status_code=404, detail=f"직업을 찾을 수 없습니다: {job}")

    if not repo.is_job_processed(job_obj.id):
        if builds.try_start(job_obj):
            background_tasks.add_task(builds.run, job_obj)
        status = builds.status(job_obj)
        return JSONResponse(
            status_code=202,
            content=BuildStatusResponse(job=job, status=status, detail=STATUS_DETAIL[status]).model_dump(),
        )

    _ensure_top_roadmap(job_obj, repo, sangsang)
    try:
        return service.build_roadmap(job, student)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ----------------------------------------------------------------------
# 1위 세트 로드맵이 아직 없으면 지금 만들기 (요청 따라 저장, 1~7단계라서 처음 한 번은 수십 초 걸릴 수 있음)
#   - sangsang: 상상로드 서비스를 만드는 함수 (필요할 때만 만듦)
#   - has_job_roadmap이 없는 저장소(테스트용 가짜)는 건너뜀
# ----------------------------------------------------------------------
def _ensure_top_roadmap(job_obj, repo: RoadmapRepository, sangsang) -> None:
    has = getattr(repo, "has_job_roadmap", None)
    if sangsang is None or has is None or has(job_obj.id):
        return
    try:
        sangsang().make_top_roadmap(job_obj)
    except Exception as e:   # 만들지 못해도 기존처럼 (빈) 로드맵 응답은 줌
        logger.warning("[API 1] %s 1위 세트 로드맵을 만들지 못함: %s", job_obj.name, e)


# ======================================================================
# 분석 상태 확인
#   GET /roadmap/status?job=모바일 앱 개발자
# ======================================================================
@router.get("/status", response_model=BuildStatusResponse)
def get_status(
    job: str = Query(..., description="직업 이름"),
    repo: RoadmapRepository = Depends(get_repository),
    builds: RoadmapBuildService = Depends(get_build_service),
):
    job_obj = repo.find_job(job)
    if job_obj is None:
        raise HTTPException(status_code=404, detail=f"직업을 찾을 수 없습니다: {job}")
    status = builds.status(job_obj)
    detail = builds.error(job_obj) if status == "failed" else STATUS_DETAIL[status]
    return BuildStatusResponse(job=job, status=status, detail=detail or STATUS_DETAIL[status])


# ======================================================================
# 화면 2: 학기 선택 → 과목 + 과목별 관련 직무
#   GET /roadmap/semester?job=백엔드 개발자&semester=2-2
# ======================================================================
@router.get("/semester", response_model=SemesterDetailResponse)
def get_semester(
    job: str = Query(..., description="직업 이름"),
    semester: str = Query(..., pattern=r"^[1-4]-[12]$", description="학기 (예: 2-2)"),
    service: RoadmapService = Depends(get_service),
):
    try:
        return service.build_semester(job, semester)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
