"""상상로드 서비스 (Facade): 직업 선택 / 트랙 선택 → 로드맵, 요청이 올 때 실시간으로

기능 4개 (라우터·테스트 화면·미리 분석 배치가 모두 이것만 부름)
- analyze_job(직업)              : 직업 → 직무 → 과목(CRAG) → 트랙 세트 전부 + 이유   (로드맵은 안 만듦)
- recommend_jobs(세트)           : 트랙 2개 / 학과 1개 → 추천 직업 전부 + 이유 (그래프 + AI)
- get_set_roadmap(직업, 세트)    : (직업, 세트) 로드맵 1~7단계 — 직업 분석이 안 돼 있으면 먼저 분석
- saved_set_roadmap(직업, 세트)  : 저장된 로드맵만 (없으면 None, 만들지 않음)
보조
- list_sets(직업)                : 저장된 트랙 세트 전부 + 세트마다 로드맵 저장 여부 (분석된 직업만, 분석은 안 함)
- make_top_roadmap(직업)         : 1위 세트 로드맵 (기존 GET /roadmap 요청이 왔을 때만, 요청 따라 저장)
- check_set(세트)                : 세트 규칙 확인 (트랙 2개 또는 학과 1개)

패턴
- Facade      : 여러 부품(JobRoadmapBuilder, ComboRoadmapBuilder, TrackJobRecommender)을 한 입구로
- Cache-Aside : 저장된 게 있으면 읽고, 없으면 만들고 저장 (부품 안에서 함)
- Single-flight: 같은 직업 분석·같은 (직업, 세트) 로드맵을 동시에 요청하면 한 번만 만듦 (키별 잠금)
- 세트는 트랙 코드 목록으로 받음 (순서 상관없음). 직업 쪽 조합 키("T1+T2")도 split("+")로 같은 것
"""
import logging
import threading

from app.domain.models import Job
from app.domain.track_combo import ComboRoadmap, TrackCombo, combo_key
from app.repositories.roadmap_repository import RoadmapRepository
from app.repositories.track_catalog import DEPARTMENT, TRACK, TrackCatalog, track_kind
from app.repositories.track_combo_store import TrackComboStore

from app.batch.combo_roadmap import ComboRoadmapBuilder
from app.batch.job_builder import BuildReport, JobRoadmapBuilder
from app.batch.track_job_flow import TrackJobRecommender, TrackJobReport

logger = logging.getLogger(__name__)


class JobAnalysisFailed(RuntimeError):
    """직무 분석이 일부 실패해서 로드맵을 만들 수 없음 (다음 요청 때 다시 시도)"""


class SangsangRoadService:
    def __init__(self, repo: RoadmapRepository, catalog: TrackCatalog, job_builder: JobRoadmapBuilder,
                 combo_builder: ComboRoadmapBuilder, track_jobs: TrackJobRecommender, store: TrackComboStore):
        self._repo = repo
        self._cat = catalog
        self._jobs = job_builder
        self._combos = combo_builder
        self._track_jobs = track_jobs
        self._store = store
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    # ---------------- 공통 ----------------
    def find_job(self, name: str) -> Job:
        job = self._repo.find_job(name)
        if job is None:
            raise KeyError(f"없는 직업입니다: {name}")
        return job

    @staticmethod
    def set_codes(key_or_codes) -> list[str]:
        """조합 키("T1+T2") 또는 트랙 코드 목록 → 정렬한 트랙 코드"""
        codes = key_or_codes.split("+") if isinstance(key_or_codes, str) else list(key_or_codes)
        return sorted(set(c for c in codes if c))

    def _lock(self, job_id: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(job_id, threading.Lock())

    # ---------------- 직업 선택 ----------------
    def analyze_job(self, job: Job) -> BuildReport:
        """직업 분석 (했으면 저장된 것 재사용, 빠름). 같은 직업 동시 요청은 한 번만 분석"""
        with self._lock(job.id):
            return self._jobs.ensure(job)

    # ---------------- 트랙 선택 ----------------
    def recommend_jobs(self, track_codes) -> TrackJobReport:
        """세트 → 추천 직업 + 이유 (저장했으면 재사용). 규칙에 안 맞으면 TrackSelectionError"""
        return self._track_jobs.recommend(self.set_codes(track_codes))

    # ---------------- 로드맵 (두 흐름 공통) ----------------
    def get_set_roadmap(self, job: Job, track_codes) -> tuple[BuildReport, ComboRoadmap]:
        """(직업, 세트) 로드맵: 직업 분석(필요하면) → 저장된 로드맵 or 1~7단계로 만들고 저장"""
        report = self.analyze_job(job)
        if not report.done:
            raise JobAnalysisFailed(f"{job.name} 직무 분석이 일부 실패해서 로드맵을 만들 수 없어요: {', '.join(report.failed)}")
        return report, self._combos.get_or_build_for_tracks(job, self.set_codes(track_codes))

    def track_options(self) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
        """트랙으로 시작에서 고를 수 있는 것: ([(트랙 코드, 이름)], [(학과 코드, 이름)]) — 전공 트랙만, 이름순"""
        tracks, departments = [], []
        for code, t in self._cat.tracks.items():
            if not self._cat.is_major(code):
                continue
            kind = track_kind(t.name)
            if kind == TRACK:
                tracks.append((code, t.name))
            elif kind == DEPARTMENT:
                departments.append((code, t.name))
        return sorted(tracks, key=lambda x: x[1]), sorted(departments, key=lambda x: x[1])

    def check_set(self, track_codes) -> list[str]:
        """세트 규칙 확인 → 정렬한 트랙 코드. 트랙 2개 / 학과 1개가 아니면 TrackSelectionError"""
        return self._track_jobs.check(self.set_codes(track_codes))

    def list_sets(self, job: Job) -> list[tuple[TrackCombo, bool]]:
        """저장된 트랙 세트 (순위순) + 세트마다 로드맵이 저장돼 있는지"""
        return [(c, self._store.get_combo_roadmap(job.id, c.key) is not None) for c in self._store.list_combos(job.id)]

    def make_top_roadmap(self, job: Job) -> ComboRoadmap | None:
        """1위 세트 로드맵을 요청 때 만들기 (저장돼 있으면 그대로). 세트가 없으면 None"""
        report = self.analyze_job(job)
        if not report.done or not report.combos:
            return None
        return self.get_set_roadmap(job, report.combos[0].key)[1]

    def saved_set_roadmap(self, job: Job, track_codes) -> ComboRoadmap | None:
        """저장된 로드맵만 (화면에 '저장됨' 표시용, DB면 과목별 이유를 다시 붙임)"""
        saved = self._store.get_combo_roadmap(job.id, combo_key(self.set_codes(track_codes)))
        return self._combos.restore(job, saved) if saved else None
