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
import logging
import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse

from app.batch.track_jobs import TrackSelectionError
from app.repositories.roadmap_repository import RoadmapRepository
from app.roadmap.service import JobAnalysisFailed, SangsangRoadService
from ...services.build_service import RoadmapBuildService
from app.repositories.course_catalog import CourseCatalog
from app.repositories.user_roadmap_repository import UserRoadmap, UserRoadmapRepository
from ..deps import (get_build_service, get_course_catalog_or_none, get_optional_student_id, get_repository,
                    get_sangsang_service, get_user_roadmap_repository_or_none)
from ..schemas.roadmap import BuildStatusResponse
from ..schemas.sangsang import (CourseDutyOut, EvidenceOut, JobMatchOut, JobSetsResponse, DutyOut, RoadmapCourseOut,
                                RoadmapSemesterOut, SetRoadmapResponse, TrackJobsResponse, TrackOptionOut, TrackRef,
                                TrackSetOut, TracksResponse)
from .roadmap import STATUS_DETAIL

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sangsang", tags=["sangsang"])
ANALYZING = {202: {"model": BuildStatusResponse, "description": "직업 분석 중 (status로 확인 후 다시 요청)"}}
UNKNOWN_GROUP = "미분류"   # 소속을 모르는 트랙·학과 (화면은 "기타"로 표시)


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


def _course_duties(repo: RoadmapRepository, job, course_codes: list[str]) -> dict[str, list[CourseDutyOut]]:
    """과목 → 연결된 직무 (duty_courses, 예전 GET /roadmap/semester와 같은 출처)
    - 직무마다 1개로 묶음 (관련도는 가장 높은 것, 능력단위는 모두)
    - 이 직업의 직무(selected) 먼저, 그다음 관련도 높은 순
    - 교양·트랙 전선처럼 분석된 직무와 이어진 적 없는 과목은 빈 목록"""
    codes = set(course_codes)
    links = [l for l in repo.list_links(course_ids=list(codes)) if l.course_id in codes]
    if not links:
        return {}
    mine = {d.id for d in repo.list_job_duties(job.id)}
    names = {d.id: d.name for d in repo.get_duties(list({l.duty_id for l in links}))}
    best: dict[tuple[str, str], dict] = {}
    for l in links:
        item = best.setdefault((l.course_id, l.duty_id), {"relevance": 0.0, "units": []})
        item["relevance"] = max(item["relevance"], l.weight)
        if l.ncs_unit and l.ncs_unit not in item["units"]:
            item["units"].append(l.ncs_unit)
    out: dict[str, list[CourseDutyOut]] = {}
    for (course, duty), item in best.items():
        out.setdefault(course, []).append(CourseDutyOut(
            code=duty, name=names.get(duty, duty), selected=duty in mine,
            relevance=round(item["relevance"], 4), ncs_units=item["units"]))
    for duties in out.values():
        duties.sort(key=lambda d: (not d.selected, -d.relevance))
    return out


def _record_open(mine: UserRoadmapRepository | None, student_id: str | None, job, codes: list[str]) -> UserRoadmap | None:
    """로그인한 학생이 이 로드맵을 열었다고 기록 (손님은 안 함). 기록에 실패해도 로드맵은 보여 줌"""
    if student_id is None or mine is None:
        return None
    try:
        return mine.record_open(student_id, job.id, codes)
    except Exception:                      # 예: user_roadmaps 표가 아직 없음 (학번은 로그에 남기지 않음)
        logger.exception("유저별 로드맵 기록 실패: 직업 %s, 세트 %s", job.id, _set_value(codes))
        return None


def _ratio(score: float, top: float) -> float:
    return round(min(max(score / top, 0.0), 1.0), 4) if top > 0 else 0.0


# ======================================================================
# 트랙으로 시작 1: 고를 수 있는 트랙·학과
#   GET /sangsang/tracks
# ======================================================================
#   - 목록(어떤 트랙·학과를 고를 수 있나)은 지금처럼 상상로드 서비스, 소속(group)은 DB에서 트랙 코드로 찾음
#   - DB에 없는 코드는 빼지 않고 group "미분류"
@router.get("/tracks", response_model=TracksResponse)
def get_tracks(service: SangsangRoadService = Depends(get_sangsang_service),
               repo: RoadmapRepository = Depends(get_repository)):
    tracks, departments = service.track_options()
    get_groups = getattr(repo, "track_groups", None)
    groups = get_groups() if get_groups else {}

    def out(items):
        return [TrackOptionOut(code=c, name=n, group=groups.get(c) or UNKNOWN_GROUP) for c, n in items]

    return TracksResponse(tracks=out(tracks), departments=out(departments))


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
#   - 로그인했으면 이 학생의 로드맵으로 기록하고(user_roadmaps) 전에 고른 과목도 같이 줌, 토큰이 틀리면 401
# ======================================================================
@router.get("/roadmap", response_model=SetRoadmapResponse, responses=ANALYZING)
def get_set_roadmap(
    background_tasks: BackgroundTasks,
    job: str = Query(..., description="직업 이름"),
    set: str = Query(..., description="트랙 코드 (쉼표로 이음, 예: V021,V022 / 학과는 하나)"),
    service: SangsangRoadService = Depends(get_sangsang_service),
    repo: RoadmapRepository = Depends(get_repository),
    builds: RoadmapBuildService = Depends(get_build_service),
    catalog: CourseCatalog | None = Depends(get_course_catalog_or_none),
    student_id: str | None = Depends(get_optional_student_id),
    mine: UserRoadmapRepository | None = Depends(get_user_roadmap_repository_or_none),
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
    duties = _course_duties(repo, job_obj, [c["code"] for s in roadmap.semesters for c in s["courses"]])

    def course_out(c: dict) -> RoadmapCourseOut:
        return RoadmapCourseOut(**c, description=catalog.description(c["code"]) if catalog else "",
                                duties=duties.get(c["code"], []))

    record = _record_open(mine, student_id, job_obj, codes) if roadmap.stored else None
    return SetRoadmapResponse(
        job=job_obj.name, set=_set_value(codes),
        tracks=[TrackRef(code=c, name=n) for c, n in zip(codes, roadmap.track_names)],
        total_credits=sum(s["credits"] for s in roadmap.semesters),
        semesters=[RoadmapSemesterOut(semester=s["semester"], credits=s["credits"],
                                      courses=[course_out(c) for c in s["courses"]])
                   for s in roadmap.semesters],
        cached=cached, stored=roadmap.stored,
        roadmap_hash=record.hash if record else None, selected_courses=record.selected_courses if record else None,
    )
