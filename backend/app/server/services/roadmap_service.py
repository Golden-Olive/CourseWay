"""로드맵 조립 로직 (저장소에서 꺼낸 데이터를 화면용 구조로 묶음)"""
import logging

from ..api.schemas.roadmap import (
    CourseDetail,
    CourseSummary,
    JobLinkOut,
    NcsCoverage,
    RoadmapResponse,
    SemesterDetailResponse,
    SemesterRoadmap,
)
from ..domain.models import Course, CourseJobLink
from ..repositories.roadmap_repository import RoadmapRepository

logger = logging.getLogger(__name__)

SEMESTER_ORDER = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]
HIGH, MID = 0.7, 0.4    # 관련도 구간 기준 (high ≥ 0.7, mid ≥ 0.4, 그 외 low)


class NotFoundError(Exception):
    """직무나 학기를 찾을 수 없을 때 (라우터에서 404로 변환)"""


class RoadmapService:
    def __init__(self, repo: RoadmapRepository):
        self._repo = repo

    # ==================================================================
    # API 1: 직업 선택 → 전체 학기 로드맵
    #   1. 직무 찾기 (없으면 NotFoundError)
    #   2. 전체 과목 + 이 직무의 연결 조회
    #   3. 과목마다 관련도(가장 높은 연결 점수)를 high/mid/low/none으로 변환
    #   4. 학기 순서대로 묶고, 학기 안에서는 관련도 높은 과목이 위로
    #   5. NCS 커버율 계산 (직무가 요구하는 능력단위 중 연결된 것)
    # ==================================================================
    def build_roadmap(self, job_name: str) -> RoadmapResponse:
        logger.info("[API 1] 전체 학기 로드맵 조립: %s", job_name)
        job = self._repo.find_job(job_name)
        if job is None:
            logger.info("    직무 없음 → 404")
            raise NotFoundError(f"직무를 찾을 수 없습니다: {job_name}")
        logger.info("  [1] 직무 찾기 → %s", job.id)

        links = self._repo.list_links(job_id=job.id)
        best = self._best_relevance(links)
        logger.info("  [2] 이 직무의 연결 %d개, 연결된 과목 %d개", len(links), len(best))
        logger.info("  [3] 학기별 묶기 (관련도 높은 과목이 위로)")

        semesters = []
        for sem in SEMESTER_ORDER:
            courses = self._repo.list_courses(semester=sem)
            if not courses:
                continue
            courses = sorted(courses, key=lambda c: -best.get(c.id, -1))
            logger.info(
                "      %s: %s", sem,
                ", ".join(f"{c.name}({self._level(best.get(c.id))})" for c in courses),
            )
            semesters.append(SemesterRoadmap(
                semester=sem,
                credits=self._sum_credits(courses),
                courses=[
                    CourseSummary(
                        id=c.id, name=c.name, credit=c.credit, required=c.required,
                        relevance=self._level(best.get(c.id)),
                    )
                    for c in courses
                ],
            ))

        required_units = self._repo.list_job_units(job.id)
        linked_units = {l.ncs_unit for l in links if l.ncs_unit}
        covered = [u for u in required_units if u in linked_units]
        missing = [u for u in required_units if u not in linked_units]
        logger.info("  [4] NCS 커버율 %d/%d, 부족: %s", len(covered), len(required_units), missing or "없음")

        return RoadmapResponse(
            job=job.name,
            semesters=semesters,
            ncs_coverage=NcsCoverage(
                covered=len(covered), total=len(required_units),
                units=covered, missing=missing,
            ),
        )

    # ==================================================================
    # API 2: 학기 선택 → 그 학기 과목 + 과목별 관련 직무
    #   1. 직무 찾기, 학기 과목 조회 (없으면 NotFoundError)
    #   2. 이 과목들에 걸린 연결을 직무 상관없이 전부 조회
    #   3. 과목마다 NCS 능력단위, 관련 직무 목록 구성
    #      - 선택한 직무는 selected=True로 맨 위
    #      - 나머지는 관련도 높은 순
    # ==================================================================
    def build_semester(self, job_name: str, semester: str) -> SemesterDetailResponse:
        logger.info("[API 2] 학기 상세 조립: %s, %s학기", job_name, semester)
        job = self._repo.find_job(job_name)
        if job is None:
            logger.info("    직무 없음 → 404")
            raise NotFoundError(f"직무를 찾을 수 없습니다: {job_name}")
        courses = self._repo.list_courses(semester=semester)
        if not courses:
            logger.info("    과목 없음 → 404")
            raise NotFoundError(f"해당 학기의 과목이 없습니다: {semester}")
        logger.info("  [1] %s학기 과목 %d개", semester, len(courses))

        links = self._repo.list_links(course_ids=[c.id for c in courses])
        job_names = {j.id: j.name for j in self._repo.list_jobs()}
        logger.info("  [2] 이 과목들의 연결 %d개 (모든 직무)", len(links))
        logger.info("  [3] 과목별 관련 직무 (* = 선택한 직무)")

        details = []
        for c in courses:
            mine = [l for l in links if l.course_id == c.id]
            jobs = sorted(
                (
                    JobLinkOut(
                        name=job_names.get(l.job_id, l.job_id),
                        selected=(l.job_id == job.id),
                        ncs_unit=l.ncs_unit,
                        relevance=l.relevance,
                        source=l.source,
                        status=l.status,
                    )
                    for l in mine
                ),
                key=lambda j: (not j.selected, -j.relevance),
            )
            logger.info(
                "      %s → %s", c.name,
                ", ".join(f"{j.name}{'*' if j.selected else ''}({j.relevance:.2f},{j.source})" for j in jobs)
                or "관련 직무 없음",
            )
            details.append(CourseDetail(
                id=c.id, name=c.name, credit=c.credit, required=c.required,
                ncs_units=sorted({l.ncs_unit for l in mine if l.ncs_unit}),
                jobs=jobs,
            ))

        return SemesterDetailResponse(job=job.name, semester=semester, courses=details)

    # ------------------------------------------------------------------
    # 과목별로 가장 높은 연결 점수
    # ------------------------------------------------------------------
    @staticmethod
    def _best_relevance(links: list[CourseJobLink]) -> dict[str, float]:
        best: dict[str, float] = {}
        for l in links:
            best[l.course_id] = max(best.get(l.course_id, 0.0), l.relevance)
        return best

    # ------------------------------------------------------------------
    # 점수 → 화면용 등급 (연결이 없으면 none)
    # ------------------------------------------------------------------
    @staticmethod
    def _level(score: float | None) -> str:
        if score is None:
            return "none"
        if score >= HIGH:
            return "high"
        if score >= MID:
            return "mid"
        return "low"

    # ------------------------------------------------------------------
    # 학점 합계 (한 과목이라도 학점이 없으면 None)
    # ------------------------------------------------------------------
    @staticmethod
    def _sum_credits(courses: list[Course]) -> int | None:
        if any(c.credit is None for c in courses):
            return None
        return sum(c.credit for c in courses)
