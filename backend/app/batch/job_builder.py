"""직업 1개 분석 (실시간 분석과 미리 분석 배치가 같이 쓰는 핵심 흐름, 상상로드 서비스의 analyze_job)

흐름
1. 이 직업을 분석한 적 있음? → 있으면 저장된 트랙 조합을 읽고 끝
2. [A] 직업 → 직무 목록 찾기 → 바로 저장 (job_duties, 화면의 '이 직업에 필요한 직무'도 이것을 읽음)
3. 직무마다
   - 이 직무를 분석한 적 있음? → 있으면 건너뜀 (저장된 연결 재사용)
   - 없으면 [B] CRAG로 관련 과목 추출 → 저장 (duty_courses)
4. 실패한 직무가 없으면
   - 트랙 조합 (#78): 직업 관련 과목으로 트랙 2개 세트 + 학과 1개를 전부 뽑고(TrackComboFinder)
     조합마다 추천 이유를 쓰고(ComboExplainer, LLM) 저장 (TrackComboStore → DB job_track_matches)
     · 이미 저장한 조합이 있으면 다시 만들지 않음 (LLM 비용 없음)
     · 조합 부품을 안 넣으면 이 단계는 건너뜀 (그때는 예전처럼 TrackRecommender로 트랙 2개)
   - '분석 끝남' 표시 (DB 저장소는 트랙 조합이 저장돼 있으면 분석 끝남)
   (실패가 있으면 둘 다 안 함 → 다음에 다시 시도, job_duties는 다음에 새로 덮어씀)
5. 로드맵은 여기서 만들지 않음: 조합을 고르는 요청이 오면 그때 만듦 (combo_roadmap.py, 1위 조합도 같음)
   * 조합 부품을 안 넣은 예전 조립이면 예전처럼 기본 로드맵(TrackRecommender 트랙 2개)을 저장함
"""
import logging
import time
from dataclasses import dataclass, field

from app.crag.models import CRAGEvidence
from app.domain.models import Job
from app.domain.track_combo import TrackCombo
from app.helpers.failure_log import record_failure
from app.repositories.roadmap_repository import RoadmapRepository
from app.repositories.track_combo_store import TrackComboStore

from .base_data import BaseDataWriter
from .combo_explainer import ComboExplainer
from .duty_linker import DutyLinker
from .interfaces import DutyFinder
from .roadmap_composer import RoadmapComposer
from .roadmap_planner import RoadmapPlanner
from .track_combos import TrackComboFinder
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
    evidence: dict[str, CRAGEvidence] = field(default_factory=dict)  # 직무 코드 → 이번에 모은 근거 (새로 분석한 직무만)
    placements: dict[str, int] = field(default_factory=dict)  # 저장한 로드맵 {과목: semester_no} (빈 학기 채우기에 씀)
    track_codes: list[str] = field(default_factory=list)      # 추천 트랙 코드 (빈 학기 채우기 후보)
    fills: list[dict] = field(default_factory=list)           # 빈 학기 채우기 기록 (학기, 웹 검색어, 고른 과목, 근거)
    combos: list[TrackCombo] = field(default_factory=list)    # 트랙 조합 (점수순, 추천 이유 포함)
    timings: dict[str, float | None] = field(default_factory=dict)   # 단계별 걸린 시간(초), 재사용해서 안 한 단계는 None
    #   analysis: 직무·과목 분석 / default_roadmap: 기본 로드맵 / combo_find: 트랙 조합 뽑기
    #   combo_explain: 추천 이유(AI) / total: 전체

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
        base_data: BaseDataWriter | None = None,
        combo_finder: TrackComboFinder | None = None,
        combo_explainer: ComboExplainer | None = None,
        combo_store: TrackComboStore | None = None,
    ):
        self._repo = repo
        self._finder = finder
        self._linker = linker
        self._planner = planner or RoadmapPlanner()
        self._recommender = recommender      # 없으면 기본 로드맵을 저장하지 않음
        self._composer = composer
        self._base_data = base_data          # DB 저장소일 때만 (저장 직전에 직무·과목·트랙이 DB에 있는지 확인 + 과목 요약·권장 학기 보충)
        self._combo_finder = combo_finder    # 셋 다 있어야 트랙 조합을 만듦
        self._combo_explainer = combo_explainer
        self._combo_store = combo_store

    def _ensure_base(self, duty_codes=(), course_codes=(), track_names=()) -> None:
        if self._base_data is not None:
            self._base_data.ensure(duty_codes, course_codes, track_names)

    def _save_roadmap(self, job: Job, report: BuildReport) -> None:
        """직업 관련 과목 → 추천 트랙 → 교양필수·전필·전기·선수·전선 채우기 → 학기 배치(21학점) → 저장

        - 추천 트랙: 트랙 조합을 뽑았으면 1위 조합 (roadmaps job_rank 1 = 1위 조합 로드맵과 같은 것)
                     조합이 없으면 예전처럼 TrackRecommender의 트랙 2개
        - 저장소에서는 이 배치가 저장한 결과(직업 → 직무 → 과목, 기여도)만 읽음
        - 학기, 학점, 트랙, 이수구분, 선수 과목은 그래프 파일(TrackCatalog)에서 읽음
        """
        if self._recommender is None or self._composer is None:
            logger.warning("  그래프 트랙 파일이 없어서 기본 로드맵을 저장하지 않음 (학기·학점을 알 수 없음)")
            return
        courses = self._repo.list_roadmap_courses(job.id)
        duty_ids = [d.id for d in self._repo.list_job_duties(job.id)]
        if report.combos and self._combo_finder is not None:
            tracks = self._combo_finder.tracks_of(report.combos[0])
        else:
            tracks = self._recommender.recommend({c.course_id: c.weight for c in courses}, duty_ids)
        courses, prereqs = self._composer.compose(courses, tracks)
        self._ensure_base(track_names=[t.name for t in tracks])
        self._repo.save_job_tracks(job.id, [t.name for t in tracks])
        report.tracks = [t.name for t in tracks]
        report.track_codes = [t.code for t in tracks]
        report.reasons = {c.course_id: c.reason for c in courses}
        placements = self._planner.plan(courses, prereqs)
        self._ensure_base(course_codes=list(placements))
        self._repo.save_job_roadmap(job.id, placements)
        report.placements = dict(placements)

    def _save_combos(self, job: Job, report: BuildReport) -> None:
        """트랙 조합 전부 + 추천 이유 → 저장 (이미 저장했으면 읽기만)"""
        if self._combo_finder is None or self._combo_explainer is None or self._combo_store is None:
            return
        if self._combo_store.has_combos(job.id):
            report.combos = self._combo_store.list_combos(job.id)
            report.timings.update(combo_find=None, combo_explain=None)
            logger.info("  이미 만든 트랙 조합 %d개 → 그대로 씀", len(report.combos))
            return
        duties = self._repo.list_job_duties(job.id)
        names = {d.id: d.name for d in duties}
        course_duties: dict[str, list[str]] = {}
        for link in self._repo.list_links(duty_ids=[d.id for d in duties]):
            course_duties.setdefault(link.course_id, [])
            if names.get(link.duty_id) and names[link.duty_id] not in course_duties[link.course_id]:
                course_duties[link.course_id].append(names[link.duty_id])
        courses = {c.course_id: c.weight for c in self._repo.list_roadmap_courses(job.id)}
        start = time.perf_counter()
        combos = self._combo_finder.find(courses, course_duties, [d.id for d in duties])
        report.timings["combo_find"] = round(time.perf_counter() - start, 2)
        start = time.perf_counter()
        self._combo_explainer.explain(job.name, [d.name for d in duties], combos)
        report.timings["combo_explain"] = round(time.perf_counter() - start, 2)
        self._ensure_base(track_names=sorted({n for c in combos for n in c.track_names}))
        self._combo_store.save_combos(job.id, combos)
        report.combos = combos

    def _timed_roadmap(self, job: Job, report: BuildReport) -> None:
        """조합 부품이 있으면 로드맵을 미리 만들지 않음 (요청 때 실시간), 없으면 예전처럼 기본 로드맵 저장"""
        if self._combos_on():
            report.tracks = list(report.combos[0].track_names) if report.combos else []
            report.track_codes = list(report.combos[0].track_codes) if report.combos else []
            report.timings["default_roadmap"] = None
            return
        start = time.perf_counter()
        self._save_roadmap(job, report)
        report.timings["default_roadmap"] = round(time.perf_counter() - start, 2)

    def _combos_on(self) -> bool:
        return self._combo_finder is not None and self._combo_explainer is not None and self._combo_store is not None

    def ensure(self, job: Job) -> BuildReport:
        report = BuildReport(job=job.name)
        logger.info("[직업] %s", job.name)
        started = time.perf_counter()

        if self._repo.is_job_processed(job.id):
            logger.info("  이미 분석된 직업 → 저장된 트랙 조합 그대로 (로드맵은 요청 때)")
            report.timings["analysis"] = None
            self._save_combos(job, report)
            self._timed_roadmap(job, report)
            report.timings["total"] = round(time.perf_counter() - started, 2)
            report.cached = True
            return report

        duties = self._finder.find_duties(job)
        report.duties = [d.name for d in duties]
        self._ensure_base(duty_codes=[d.id for d in duties])
        self._repo.save_job_duties(job.id, duties)          # 직무 목록은 찾자마자 저장 (화면에 바로 보여 줄 수 있게)

        for i, duty in enumerate(duties, 1):
            logger.info("  (%d/%d) 직무 %s", i, len(duties), duty.name)
            if self._repo.is_duty_processed(duty.id):
                logger.info("    이미 분석된 직무 → 저장된 연결 재사용")
                report.reused.append(duty.name)
                continue
            try:
                links, report.evidence[duty.id] = self._linker.link_with_evidence(duty)
            except Exception as e:
                logger.warning("    실패: %s", e)
                record_failure("warm", f"직업 {job.name} / 직무 {duty.name}", e)
                report.failed.append(duty.name)
                continue
            self._ensure_base(course_codes=[l.course_id for l in links])
            self._repo.save_duty_links(duty.id, links)
            report.processed.append(duty.name)

        report.timings["analysis"] = round(time.perf_counter() - started, 2)
        if report.failed:
            logger.info("  실패한 직무 %d개 → 트랙 조합·로드맵을 저장하지 않음 (다음에 다시 시도)", len(report.failed))
        else:
            self._save_combos(job, report)
            self._timed_roadmap(job, report)
            self._repo.mark_job_processed(job.id)
        report.timings["total"] = round(time.perf_counter() - started, 2)
        logger.info(
            "  결과: 직무 %d, 재사용 %d, 새로 분석 %d, 실패 %d",
            len(report.duties), len(report.reused), len(report.processed), len(report.failed),
        )
        return report
