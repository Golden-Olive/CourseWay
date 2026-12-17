"""직업 1개의 로드맵 데이터 만들기 (배치와 실시간 분석이 같이 쓰는 핵심 흐름)

흐름
1. 이 직업을 분석한 적 있음? → 있으면 기본 로드맵만 다시 저장하고 끝
2. [A] 직업 → 직무 목록 찾기
3. 직무마다
   - 이 직무를 분석한 적 있음? → 있으면 건너뜀 (저장된 연결 재사용)
   - 없으면 [B] CRAG로 관련 과목 추출 → 저장 (duty_courses)
4. 실패한 직무가 없으면 직업 → 직무 저장 (job_duties)
   + 직업 기본 로드맵 저장 (학기 배치 후 roadmaps, roadmap_courses) + '분석 끝남' 표시
   (실패가 있으면 셋 다 안 함 → 다음에 다시 시도)
   * DB 저장소는 "job_duties에 행이 있으면 분석 끝남"으로 보기 때문에
     job_duties는 마지막에 저장함
"""
import logging
from dataclasses import dataclass, field

from app.domain.models import Job
from app.repositories.roadmap_repository import RoadmapRepository

from .duty_linker import DutyLinker
from .interfaces import DutyFinder
from .roadmap_composer import RoadmapComposer
from .roadmap_planner import RoadmapPlanner
from .track_recommender import TrackRecommender

logger = logging.getLogger(__name__)


# ======================================================================
# 실행 결과 요약
# ======================================================================
@dataclass
class BuildReport:
    job: str
    cached: bool = False                                 # 이미 분석된 직업이라서 바로 끝남
    duties: list[str] = field(default_factory=list)      # [A]에서 찾은 직무
    reused: list[str] = field(default_factory=list)      # 이미 분석된 직무 (재사용)
    processed: list[str] = field(default_factory=list)   # 이번에 새로 분석한 직무
    failed: list[str] = field(default_factory=list)      # 실패한 직무
    tracks: list[str] = field(default_factory=list)      # 추천 트랙 (로드맵 뼈대)
    reasons: dict[str, str] = field(default_factory=dict)  # 로드맵 과목 → 들어간 이유

    @property
    def done(self) -> bool:
        return self.cached or not self.failed


# ======================================================================
# JobRoadmapBuilder
#   - 생성자로 저장소, 직무 찾기, 직무 분석기를 받음 (의존성 주입)
# ======================================================================
class JobRoadmapBuilder:
    def __init__(
        self, repo: RoadmapRepository, finder: DutyFinder, linker: DutyLinker,
        planner: RoadmapPlanner | None = None,
        recommender: TrackRecommender | None = None,
        composer: RoadmapComposer | None = None,
    ):
        self._repo = repo
        self._finder = finder
        self._linker = linker
        self._planner = planner or RoadmapPlanner()
        self._recommender = recommender      # 없으면 트랙 뼈대 없이 직업 관련 과목만
        self._composer = composer

    def _save_roadmap(self, job: Job, report: BuildReport) -> None:
        """직업 관련 과목 → 추천 트랙 2개 → 교양필수·전필·전기·선수·전선 채우기 → 학기 배치(21학점) → 저장"""
        courses = self._repo.list_roadmap_courses(job.id)
        prereqs: dict[str, set[str]] = {}
        if self._recommender is not None and self._composer is not None:
            duty_ids = [d.id for d in self._repo.list_job_duties(job.id)]
            tracks = self._recommender.recommend({c.course_id: c.weight for c in courses}, duty_ids)
            courses, prereqs = self._composer.compose(courses, tracks)
            self._repo.save_job_tracks(job.id, [t.name for t in tracks])
            report.tracks = [t.name for t in tracks]
        report.reasons = {c.course_id: c.reason for c in courses}
        placements = self._planner.plan(courses, prereqs)
        self._repo.save_job_roadmap(job.id, placements)

    def ensure(self, job: Job) -> BuildReport:
        report = BuildReport(job=job.name)
        logger.info("[직업] %s", job.name)

        if self._repo.is_job_processed(job.id):
            logger.info("  이미 분석된 직업 → 저장된 데이터로 기본 로드맵만 다시 저장")
            self._save_roadmap(job, report)
            report.cached = True
            return report

        duties = self._finder.find_duties(job)
        report.duties = [d.name for d in duties]

        for i, duty in enumerate(duties, 1):
            logger.info("  (%d/%d) 직무 %s", i, len(duties), duty.name)
            if self._repo.is_duty_processed(duty.id):
                logger.info("    이미 분석된 직무 → 저장된 연결 재사용")
                report.reused.append(duty.name)
                continue
            try:
                links = self._linker.link(duty)
            except Exception as e:
                logger.warning("    실패: %s", e)
                report.failed.append(duty.name)
                continue
            self._repo.save_duty_links(duty.id, links)
            report.processed.append(duty.name)

        if report.failed:
            logger.info("  실패한 직무 %d개 → 직업 → 직무를 저장하지 않음 (다음에 다시 시도)", len(report.failed))
        else:
            self._repo.save_job_duties(job.id, duties)
            self._save_roadmap(job, report)
            self._repo.mark_job_processed(job.id)
        logger.info(
            "  결과: 직무 %d, 재사용 %d, 새로 분석 %d, 실패 %d",
            len(report.duties), len(report.reused), len(report.processed), len(report.failed),
        )
        return report
