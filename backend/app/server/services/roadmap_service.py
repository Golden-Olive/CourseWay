"""로드맵 조립 로직 (저장소에서 꺼낸 데이터를 화면용 구조로 묶음, 저장은 안 함)

DB만 읽음 (그래프 파일은 안 읽음). 로그인한 학생의 수강 과목은 라우터가 Student로 넘겨줌
- 직업 → 직무 (job_duties), 직무 → 과목 (duty_courses)
- 직업 기본 로드맵 (roadmaps + roadmap_courses): 배치가 21학점 규칙으로 배치한 {과목: 학기}
화면용 JSON
- API 1: 직업 기본 로드맵의 과목들을 학기(1-1 ~ 4-2)별로 묶음
         학생이 있으면 들은 학기는 학생 과목 그대로, 그 뒤 학기만 기본 로드맵
- API 2: 기본 로드맵에서 학기 하나의 과목마다 관련 직무 목록
"""
import logging

from ..api.schemas.roadmap import (
    CourseDetail,
    CourseSummary,
    DutyLinkOut,
    KindOut,
    NcsCoverage,
    RoadmapResponse,
    SemesterDetailResponse,
    SemesterRoadmap,
)
from app.domain.models import Course, DutyCourseLink, Student, TakenCourse
from app.repositories.course_catalog import CourseCatalog
from app.repositories.roadmap_repository import RoadmapRepository
from app.repositories.track_catalog import same_course_key

logger = logging.getLogger(__name__)

SEMESTER_ORDER = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]
# 학생 데이터에서 필수로 보는 이수구분 (선택필수교양, 전공기초는 필수가 아님)
REQUIRED_CATEGORIES = {"필수교양", "교양필수", "전공필수", "전공지정(전필)"}
LEVELED_COURSE = "영어커뮤니케이션"    # 단계(Ⅰ~Ⅲ) 중 하나만 들으면 되는 과목
HIGH, MID = 0.7, 0.4    # 관련도 구간 기준 (high ≥ 0.7, mid ≥ 0.4, 그 외 low)


class NotFoundError(Exception):
    """직업이나 학기를 찾을 수 없을 때 (라우터에서 404로 변환)"""


class RoadmapService:
    def __init__(self, repo: RoadmapRepository, catalog: CourseCatalog | None = None):
        self._repo = repo
        self._catalog = catalog     # 과목 이수구분·설명 (courses.json). 없으면 kinds·description은 비움

    # ==================================================================
    # API 1: 직업 선택 → 전체 학기 로드맵
    #   1. 직업 찾기 (없으면 NotFoundError)
    #   2. 직업의 직무 → 그 직무들의 과목 연결 조회
    #   3. 과목마다 관련도(가장 높은 기여도 weight)를 high/mid/low/none으로 변환
    #   4. 저장된 기본 로드맵(roadmap_courses)을 학기 순서대로 묶고, 학기 안에서는 관련도 높은 과목이 위로
    #      - student가 있으면 들은 학기는 학생 과목 그대로, 그 뒤 학기만 로드맵 (이미 들은 과목은 뺌)
    #   5. 직무 커버율 (직업의 직무 중 관련 과목이 있는 것)
    # ==================================================================
    def build_roadmap(self, job_name: str, student: Student | None = None) -> RoadmapResponse:
        logger.info("[API 1] 전체 학기 로드맵 조립: %s", job_name)
        job = self._repo.find_job(job_name)
        if job is None:
            logger.info("    직업 없음 → 404")
            raise NotFoundError(f"직업을 찾을 수 없습니다: {job_name}")
        duties = self._repo.list_job_duties(job.id)
        logger.info("  [1] 직업 %s → 직무 %d개 %s", job.id, len(duties), [d.name for d in duties])

        links = self._repo.list_links(duty_ids=[d.id for d in duties])
        best = self._best_relevance(links)
        logger.info("  [2] 직무-과목 연결 %d개, 관련 과목 %d개", len(links), len(best))
        tracks = self._repo.list_job_tracks(job.id)
        logger.info("  [3] 추천 트랙 %s, 학기별 묶기 (관련도 높은 과목이 위로)", tracks)

        by_semester = self._roadmap_courses(job.id)
        semesters = []
        if student is not None:
            semesters = self._taken_semesters(student, best, tracks)
            by_semester = self._remaining_courses(by_semester, student)
            logger.info("      학생이 들은 학기 %d개, 남은 학기 %d개", len(semesters), len(by_semester))
        for sem in SEMESTER_ORDER:
            courses = by_semester.get(sem, [])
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
                        kinds=self._kinds(c.id, tracks),
                        description=self._catalog.description(c.id) if self._catalog else "",
                    )
                    for c in courses
                ],
            ))

        linked = {l.duty_id for l in links}
        covered = [d.name for d in duties if d.id in linked]
        missing = [d.name for d in duties if d.id not in linked]
        logger.info("  [4] 직무 커버율 %d/%d, 부족: %s", len(covered), len(duties), missing or "없음")

        return RoadmapResponse(
            job=job.name,
            semesters=semesters,
            ncs_coverage=NcsCoverage(covered=len(covered), total=len(duties), duties=covered, missing=missing),
            tracks=tracks,
        )

    # ==================================================================
    # API 2: 학기 선택 → 그 학기 과목 + 과목별 관련 직무
    #   1. 직업 찾기, 기본 로드맵에서 이 학기 과목 조회 (없으면 NotFoundError)
    #   2. 이 과목들에 걸린 연결을 직무 상관없이 전부 조회
    #   3. 과목마다 NCS 능력단위, 관련 직무 목록 구성
    #      - 선택한 직업의 직무는 selected=True로 맨 위
    #      - 나머지는 관련도 높은 순
    # ==================================================================
    def build_semester(self, job_name: str, semester: str) -> SemesterDetailResponse:
        logger.info("[API 2] 학기 상세 조립: %s, %s학기", job_name, semester)
        job = self._repo.find_job(job_name)
        if job is None:
            logger.info("    직업 없음 → 404")
            raise NotFoundError(f"직업을 찾을 수 없습니다: {job_name}")
        courses = self._roadmap_courses(job.id).get(semester, [])
        if not courses:
            logger.info("    과목 없음 → 404")
            raise NotFoundError(f"해당 학기의 과목이 없습니다: {semester}")
        logger.info("  [1] %s학기 과목 %d개", semester, len(courses))

        my_duties = {d.id for d in self._repo.list_job_duties(job.id)}
        links = self._repo.list_links(course_ids=[c.id for c in courses])
        duty_names = {d.id: d.name for d in self._repo.get_duties(list({l.duty_id for l in links}))}
        logger.info("  [2] 이 과목들의 연결 %d개 (모든 직무)", len(links))
        logger.info("  [3] 과목별 관련 직무 (* = 선택한 직업의 직무)")

        details = []
        for c in courses:
            mine = [l for l in links if l.course_id == c.id]
            duties = sorted(
                (
                    DutyLinkOut(
                        name=duty_names.get(l.duty_id, l.duty_id),
                        selected=(l.duty_id in my_duties),
                        ncs_unit=l.ncs_unit,
                        relevance=l.weight,
                        source=l.source,
                        status=l.status,
                    )
                    for l in mine
                ),
                key=lambda d: (not d.selected, -d.relevance),
            )
            logger.info(
                "      %s → %s", c.name,
                ", ".join(f"{d.name}{'*' if d.selected else ''}({d.relevance:.2f},{d.source})" for d in duties)
                or "관련 직무 없음",
            )
            details.append(CourseDetail(
                id=c.id, name=c.name, credit=c.credit, required=c.required,
                ncs_units=sorted({l.ncs_unit for l in mine if l.ncs_unit}),
                duties=duties,
            ))

        return SemesterDetailResponse(job=job.name, semester=semester, courses=details)

    # ------------------------------------------------------------------
    # 과목 이수구분 (courses.json, 직업 추천 트랙 기준)
    # ------------------------------------------------------------------
    def _kinds(self, course_id: str, tracks: list[str]) -> list[KindOut]:
        if self._catalog is None:
            return []
        return [KindOut(track=t, type=k) for t, k in self._catalog.kinds(course_id, tracks)]

    # ------------------------------------------------------------------
    # 직업 기본 로드맵 → {학기: [과목]}
    #   - 학기: roadmap_courses.semester_no (1 → 1-1 ... 8 → 4-2)
    #   - 과목 이름, 학점, 필수: courses 표
    # ------------------------------------------------------------------
    def _roadmap_courses(self, job_id: str) -> dict[str, list[Course]]:
        placements = self._repo.get_job_roadmap(job_id)
        info = {c.id: c for c in self._repo.list_courses()}
        result: dict[str, list[Course]] = {}
        for code, no in placements.items():
            c = info.get(code)
            if c is None or not 1 <= no <= len(SEMESTER_ORDER):
                continue
            sem = SEMESTER_ORDER[no - 1]
            result.setdefault(sem, []).append(
                Course(id=c.id, name=c.name, semester=sem, credit=c.credit, required=c.required)
            )
        logger.info("      기본 로드맵 과목 %d개", sum(len(v) for v in result.values()))
        return result

    # ------------------------------------------------------------------
    # 학생이 들은 학기 (과목 순서, 이름, 학점, 이수구분은 학생 데이터 그대로)
    # ------------------------------------------------------------------
    def _taken_semesters(self, student: Student, best: dict[str, float], tracks: list[str]) -> list[SemesterRoadmap]:
        by_semester: dict[str, list[TakenCourse]] = {}
        for c in student.courses:
            by_semester.setdefault(c.semester, []).append(c)
        return [
            SemesterRoadmap(
                semester=sem,
                credits=sum(c.credits for c in by_semester[sem]),
                courses=[
                    CourseSummary(
                        id=c.code, name=c.name, credit=c.credits, required=c.category in REQUIRED_CATEGORIES,
                        relevance=self._level(best.get(c.code)), category=c.category, in_progress=c.in_progress,
                        kinds=self._kinds(c.code, tracks),
                        description=self._catalog.description(c.code) if self._catalog else "",
                    )
                    for c in by_semester[sem]
                ],
                taken=True,
            )
            for sem in SEMESTER_ORDER if sem in by_semester
        ]

    # ------------------------------------------------------------------
    # 마지막으로 들은 학기 뒤의 로드맵 과목 (이미 들은 과목은 학수번호나 이름으로 찾아서 뺌)
    # ------------------------------------------------------------------
    @classmethod
    def _remaining_courses(cls, by_semester: dict[str, list[Course]], student: Student) -> dict[str, list[Course]]:
        last = max((SEMESTER_ORDER.index(c.semester) for c in student.courses), default=-1)
        codes = {c.code for c in student.courses}
        names = {cls._same_course(c.name) for c in student.courses}
        result: dict[str, list[Course]] = {}
        for sem in SEMESTER_ORDER[last + 1:]:
            courses = [c for c in by_semester.get(sem, []) if c.id not in codes and cls._same_course(c.name) not in names]
            if courses:
                result[sem] = courses
        return result

    @staticmethod
    def _same_course(name: str) -> str:
        key = same_course_key(name)
        return key.rstrip("ⅰⅱⅲⅳ") if key.startswith(LEVELED_COURSE) else key

    # ------------------------------------------------------------------
    # 과목별로 가장 높은 기여도 (DB duty_courses.weight)
    # ------------------------------------------------------------------
    @staticmethod
    def _best_relevance(links: list[DutyCourseLink]) -> dict[str, float]:
        best: dict[str, float] = {}
        for l in links:
            best[l.course_id] = max(best.get(l.course_id, 0.0), l.weight)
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
