"""상상로드 API 엔드포인트 — 직업으로 시작 / 트랙으로 시작 → 로드맵 (요청이 올 때 실시간으로 만들고 저장)

화면 흐름
[직업으로 시작]  GET /sangsang/job/sets?job=      → 직무 + 트랙 세트 추천 (+ 이유)
                 GET /sangsang/roadmap?job=&set=  → 고른 세트의 로드맵
[트랙으로 시작]  GET /sangsang/tracks             → 고를 수 있는 트랙·학과
                 GET /sangsang/track/jobs?set=    → 직업 추천 (+ 이유)
                 GET /sangsang/roadmap?job=&set=  → 고른 직업의 로드맵 (직업으로 시작과 같은 API)
[공통]           GET /sangsang/job/status?job=    → 직업 분석 상태

- 직업 분석(약 45초)이 안 된 직업이면 뒤에서 분석을 시작하고 202 → status로 확인하다가 ready면 다시 요청
- 로드맵은 처음 요청 때 1~7단계로 만들고 저장 (7단계 웹 + AI라서 수십 초 걸릴 수 있음), 두 번째부터는 저장한 것
- 세트(set)는 트랙 코드를 쉼표로 이어서 보냄 (예: V021,V022 / 학과는 하나: Y050). 순서는 상관없음
- 모든 계산은 상상로드 서비스(app/roadmap/service.py)가 함 → 테스트 화면(tests/combo_viewer.py)과 같은 결과
"""
import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse

from app.batch.track_jobs import TrackSelectionError
from app.repositories.roadmap_repository import RoadmapRepository
from app.roadmap.service import JobAnalysisFailed, SangsangRoadService
from ...services.build_service import RoadmapBuildService
from ..deps import get_build_service, get_repository, get_sangsang_service
from ..schemas.roadmap import BuildStatusResponse
from ..schemas.sangsang import (EvidenceOut, JobMatchOut, JobSetsResponse, DutyOut, RoadmapCourseOut,
                                RoadmapSemesterOut, SetRoadmapResponse, TrackJobsResponse, TrackRef, TrackSetOut,
                                TracksResponse)
from .roadmap import STATUS_DETAIL

router = APIRouter(prefix="/sangsang", tags=["sangsang"])
ANALYZING = {202: {"model": BuildStatusResponse, "description": "직업 분석 중 (status로 확인 후 다시 요청)"}}


# ----------------------------------------------------------------------
# 도우미
# ----------------------------------------------------------------------
def _codes(raw: str) -> list[str]:
    """세트 값 → 트랙 코드 (쉼표·더하기·공백 모두 구분자로 받음)"""
    return sorted({c for c in re.split(r"[,+\s]+", raw or "") if c})


def _set_value(codes) -> str:
    return ",".join(sorted(codes))


def _job(service: SangsangRoadService, name: str):
    try:
        return service.find_job(name)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"직업을 찾을 수 없습니다: {name}")


def _check_set(service: SangsangRoadService, raw: str) -> list[str]:
    try:
        return service.check_set(_codes(raw))
    except TrackSelectionError as e:
        raise HTTPException(status_code=400, detail=str(e))


def _analyzing(job, background_tasks: BackgroundTasks, repo: RoadmapRepository,
               builds: RoadmapBuildService) -> JSONResponse | None:
    """분석 안 된 직업이면 뒤에서 분석 시작 + 202, 분석됐으면 None"""
    if repo.is_job_processed(job.id):
        return None
    if builds.try_start(job):
        background_tasks.add_task(builds.run, job)
    status = builds.status(job)
    detail = (builds.error(job) if status == "failed" else None) or STATUS_DETAIL[status]
    return JSONResponse(status_code=202, content=BuildStatusResponse(job=job.name, status=status, detail=detail).model_dump())


def _evidence(items) -> list[EvidenceOut]:
    return [EvidenceOut(track=e.track_name, course_code=e.course_code, course_name=e.course_name,
                        isu_type=e.isu_type, weight=e.weight, duties=list(e.duties)) for e in items]


def _ratio(score: float, top: float) -> float:
    return round(min(max(score / top, 0.0), 1.0), 4) if top > 0 else 0.0


# ======================================================================
# 트랙으로 시작 1: 고를 수 있는 트랙·학과
#   GET /sangsang/tracks
# ======================================================================
@router.get("/tracks", response_model=TracksResponse)
def get_tracks(service: SangsangRoadService = Depends(get_sangsang_service)):
    tracks, departments = service.track_options()
    return TracksResponse(tracks=[TrackRef(code=c, name=n) for c, n in tracks],
                          departments=[TrackRef(code=c, name=n) for c, n in departments])


# ======================================================================
# 공통: 직업 분석 상태
#   GET /sangsang/job/status?job=SW 개발자
# ======================================================================
@router.get("/job/status", response_model=BuildStatusResponse)
def get_job_status(
    job: str = Query(..., description="직업 이름"),
    service: SangsangRoadService = Depends(get_sangsang_service),
    builds: RoadmapBuildService = Depends(get_build_service),
):
    job_obj = _job(service, job)
    status = builds.status(job_obj)
    detail = (builds.error(job_obj) if status == "failed" else None) or STATUS_DETAIL[status]
    return BuildStatusResponse(job=job, status=status, detail=detail)


# ======================================================================
# 직업으로 시작: 직무 + 트랙 세트 추천 (+ 이유)
#   GET /sangsang/job/sets?job=SW 개발자
#   - 분석된 직업 → 200, 분석 안 된 직업 → 뒤에서 분석 시작 + 202
# ======================================================================
@router.get("/job/sets", response_model=JobSetsResponse, responses=ANALYZING)
def get_job_sets(
    background_tasks: BackgroundTasks,
    job: str = Query(..., description="직업 이름"),
    service: SangsangRoadService = Depends(get_sangsang_service),
    repo: RoadmapRepository = Depends(get_repository),
    builds: RoadmapBuildService = Depends(get_build_service),
):
    job_obj = _job(service, job)
    waiting = _analyzing(job_obj, background_tasks, repo, builds)
    if waiting is not None:
        return waiting
    sets = service.list_sets(job_obj)
    top = max((c.score for c, _ in sets), default=0.0)
    return JobSetsResponse(
        job=job_obj.name, code=job_obj.id,
        duties=[DutyOut(code=d.id, name=d.name, relevance=d.relevance) for d in repo.list_job_duties(job_obj.id)],
        sets=[TrackSetOut(set=_set_value(c.track_codes), rank=c.rank, kind=c.kind,
                          tracks=[TrackRef(code=code, name=name) for code, name in zip(c.track_codes, c.track_names)],
                          score=_ratio(c.score, top), reason=c.reason, evidence=_evidence(c.evidence),
                          missing_courses=list(c.missing_courses), roadmap_saved=saved)
              for c, saved in sets],
    )


# ======================================================================
# 트랙으로 시작 2: 직업 추천 (+ 이유)
#   GET /sangsang/track/jobs?set=V021,V022
#   - 트랙 2개 또는 학과 1개가 아니면 400
#   - 처음 고른 세트는 추천 이유를 AI로 쓰고 저장 (몇 초), 두 번째부터는 저장한 것
# ======================================================================
@router.get("/track/jobs", response_model=TrackJobsResponse)
def get_track_jobs(
    set: str = Query(..., description="트랙 코드 (쉼표로 이음, 예: V021,V022 / 학과는 하나)"),
    service: SangsangRoadService = Depends(get_sangsang_service),
):
    codes = _check_set(service, set)
    report = service.recommend_jobs(codes)
    top = max((m.score for m in report.matches), default=0.0)
    return TrackJobsResponse(
        set=_set_value(report.track_codes),
        tracks=[TrackRef(code=c, name=n) for c, n in zip(report.track_codes, report.track_names)],
        jobs=[JobMatchOut(rank=m.rank, job=m.job_name, code=m.job_id, score=_ratio(m.score, top), reason=m.reason,
                          evidence=_evidence(m.evidence)) for m in report.matches],
    )


# ======================================================================
# 두 흐름 공통: (직업, 세트) 로드맵
#   GET /sangsang/roadmap?job=SW 개발자&set=V021,V022
#   - 직업 분석이 안 됐으면 뒤에서 분석 시작 + 202
#   - 저장돼 있으면 바로, 없으면 1~7단계로 만들고 저장 (수십 초 걸릴 수 있음)
# ======================================================================
@router.get("/roadmap", response_model=SetRoadmapResponse, responses=ANALYZING)
def get_set_roadmap(
    background_tasks: BackgroundTasks,
    job: str = Query(..., description="직업 이름"),
    set: str = Query(..., description="트랙 코드 (쉼표로 이음, 예: V021,V022 / 학과는 하나)"),
    service: SangsangRoadService = Depends(get_sangsang_service),
    repo: RoadmapRepository = Depends(get_repository),
    builds: RoadmapBuildService = Depends(get_build_service),
):
    codes = _check_set(service, set)
    job_obj = _job(service, job)
    waiting = _analyzing(job_obj, background_tasks, repo, builds)
    if waiting is not None:
        return waiting
    cached = service.saved_set_roadmap(job_obj, codes) is not None
    try:
        _, roadmap = service.get_set_roadmap(job_obj, codes)
    except JobAnalysisFailed as e:
        raise HTTPException(status_code=409, detail=str(e))
    return SetRoadmapResponse(
        job=job_obj.name, set=_set_value(codes),
        tracks=[TrackRef(code=c, name=n) for c, n in zip(codes, roadmap.track_names)],
        total_credits=sum(s["credits"] for s in roadmap.semesters),
        semesters=[RoadmapSemesterOut(semester=s["semester"], credits=s["credits"],
                                      courses=[RoadmapCourseOut(**c) for c in s["courses"]])
                   for s in roadmap.semesters],
        cached=cached, stored=roadmap.stored,
    )
