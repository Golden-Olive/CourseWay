"""직무 1개의 로드맵 데이터 만들기 (배치와 실시간 분석이 같이 쓰는 핵심 흐름)

흐름
1. 이 직무를 분석한 적 있음? → 있으면 끝 (저장된 데이터 사용)
2. [A] 직무 → 관련 과목 후보 찾기
3. 과목마다
   - 이 과목을 분석한 적 있음? → 있으면 건너뜀 (저장된 연결 재사용)
   - 없으면 [B] CRAG로 관련 직무 추출 → 저장
4. 실패한 과목이 없으면 직무를 '분석 끝남'으로 표시
   (실패가 있으면 표시하지 않음 → 다음에 다시 시도)
"""
import logging
from dataclasses import dataclass, field

from app.server.domain.models import Job
from app.server.repositories.roadmap_repository import RoadmapRepository

from .course_linker import CourseLinker
from .interfaces import CourseFinder

logger = logging.getLogger(__name__)


# ======================================================================
# 실행 결과 요약
# ======================================================================
@dataclass
class BuildReport:
    job: str
    cached: bool = False                               # 이미 분석된 직무라서 바로 끝남
    candidates: list[str] = field(default_factory=list)  # [A]에서 찾은 과목
    reused: list[str] = field(default_factory=list)      # 이미 분석된 과목 (재사용)
    processed: list[str] = field(default_factory=list)   # 이번에 새로 분석한 과목
    failed: list[str] = field(default_factory=list)      # 실패한 과목

    @property
    def done(self) -> bool:
        return self.cached or not self.failed


# ======================================================================
# JobRoadmapBuilder
#   - 생성자로 저장소, 과목 후보 찾기, 과목 분석기를 받음 (의존성 주입)
# ======================================================================
class JobRoadmapBuilder:
    def __init__(self, repo: RoadmapRepository, finder: CourseFinder, linker: CourseLinker):
        self._repo = repo
        self._finder = finder
        self._linker = linker

    def ensure(self, job: Job) -> BuildReport:
        report = BuildReport(job=job.name)
        logger.info("[직무] %s", job.name)

        if self._repo.is_job_processed(job.id):
            logger.info("  이미 분석된 직무 → 저장된 데이터 사용")
            report.cached = True
            return report

        courses = self._finder.find_courses(job)
        report.candidates = [c.name for c in courses]

        for i, course in enumerate(courses, 1):
            logger.info("  (%d/%d) %s [%s]", i, len(courses), course.name, course.semester)
            if self._repo.is_course_processed(course.id):
                logger.info("    이미 분석된 과목 → 저장된 연결 재사용")
                report.reused.append(course.name)
                continue
            try:
                links = self._linker.link(course)
            except Exception as e:
                logger.warning("    실패: %s", e)
                report.failed.append(course.name)
                continue
            self._repo.save_course_links(course.id, links)
            report.processed.append(course.name)

        if report.failed:
            logger.info("  실패한 과목 %d개 → 직무를 '분석 끝남'으로 표시하지 않음", len(report.failed))
        else:
            self._repo.mark_job_processed(job.id)
        logger.info(
            "  결과: 후보 %d, 재사용 %d, 새로 분석 %d, 실패 %d",
            len(report.candidates), len(report.reused), len(report.processed), len(report.failed),
        )
        return report
