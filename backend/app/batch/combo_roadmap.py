"""트랙 조합을 골랐을 때 그 조합의 로드맵 만들기 (요청이 올 때 실시간, 만든 건 저장해 두고 재사용)

흐름 (기존 직업 기본 로드맵과 같은 부품을 그대로 씀, 트랙만 고른 조합으로)
1. 저장한 로드맵이 있으면 그대로 돌려줌 (같은 직업·같은 조합 요청)
2. 직업 관련 과목(배치·실시간 분석이 저장한 직무 → 과목) + 고른 트랙 2개
   → RoadmapComposer: 교양필수 · 트랙 전필·전기 · 선수 과목 · 트랙 전선 채우기
   → RoadmapPlanner : 학기 배치 (학기당 21학점, 선수 과목 순서)
3. 빈 학기 채우기 (7단계, SemesterFillStrategy: 지금은 SemesterFiller = 웹 검색 + LLM)
4. 저장 (TrackComboStore → DB는 roadmaps job_rank = 조합 순위) 후 돌려줌
* 조합은 직업 분석 때 미리 저장돼 있어야 함 (JobRoadmapBuilder가 저장). 없는 조합이면 KeyError
* 1위 조합도 다른 조합과 똑같이 요청이 올 때 만듦 (직업 분석 때 미리 만들지 않음, roadmaps job_rank 1)
* DB에는 과목별 이유 칸이 없음 → 저장한 것을 읽을 때 2번(과목 고르기)만 다시 해서 이유를 붙임
  (그때 2번에 없는 과목 = 빈 학기 채우기로 들어간 과목 → '웹 보충')
"""
import logging
import threading
import time
from dataclasses import dataclass, field

from app.domain.models import Job
from app.domain.track_combo import TrackCombo, combo_key
from app.repositories.track_catalog import DEPARTMENT, TRACK, track_kind
from app.domain.track_combo import SEMESTER_NAMES, ComboRoadmap
from app.repositories.roadmap_repository import RoadmapRepository
from app.repositories.track_catalog import TrackCatalog
from app.repositories.track_combo_store import TrackComboStore

from .base_data import BaseDataWriter
from .roadmap_composer import RoadmapComposer
from .roadmap_planner import RoadmapPlanner
from .semester_filler import SemesterFillStrategy

logger = logging.getLogger(__name__)

# 트랙 선택 쪽에서 고른, 직업 쪽 추천에 없던 세트의 이유 (65~80자, reason_length.py)
OUTSIDE_REASON = "트랙으로 시작해서 고른 세트예요. 이 직업과 이어지는 과목은 적지만 고른 트랙 과목으로 학기를 채워 로드맵을 만들었어요."


@dataclass
class _FillReport:
    """SemesterFiller가 읽고 고치는 값 (BuildReport와 같은 이름의 칸만)"""
    duties: list[str]
    placements: dict[str, int]
    reasons: dict[str, str]
    fills: list[dict] = field(default_factory=list)


class ComboRoadmapBuilder:
    def __init__(self, repo: RoadmapRepository, catalog: TrackCatalog, store: TrackComboStore,
                 composer: RoadmapComposer | None = None, planner: RoadmapPlanner | None = None,
                 filler: SemesterFillStrategy | None = None, base_data: BaseDataWriter | None = None):
        self._repo = repo
        self._base_data = base_data                 # DB 저장소일 때만 (저장 직전에 빈 학기 채우기로 들어간 과목을 DB에 넣음)
        self._cat = catalog
        self._store = store
        self._composer = composer or RoadmapComposer(catalog)
        self._planner = planner or RoadmapPlanner()
        self._filler = filler                       # 없으면 빈 학기를 채우지 않음 (테스트 등)
        self._locks: dict[tuple[str, str], threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def _lock(self, job_id: str, key: str) -> threading.Lock:
        """같은 직업·같은 조합을 동시에 요청하면 한 번만 만들고 나머지는 기다렸다가 저장한 것을 받음"""
        with self._locks_guard:
            return self._locks.setdefault((job_id, key), threading.Lock())

    def get_or_build(self, job: Job, key: str) -> ComboRoadmap:
        saved = self._store.get_combo_roadmap(job.id, key)
        if saved is not None:
            return self.restore(job, saved)
        with self._lock(job.id, key):
            saved = self._store.get_combo_roadmap(job.id, key)
            if saved is not None:
                return self.restore(job, saved)
            roadmap = self.build(job, key)
            if self._base_data is not None:
                self._base_data.ensure(course_codes=list(roadmap.placements))
            self._store.save_combo_roadmap(roadmap)
            return roadmap

    def _combo(self, job: Job, key: str) -> TrackCombo:
        combo = next((c for c in self._store.list_combos(job.id) if c.key == key), None)
        if combo is None:
            raise KeyError(f"{job.name}에 없는 트랙 조합입니다: {key}")
        return combo

    def restore(self, job: Job, saved: ComboRoadmap) -> ComboRoadmap:
        """DB에서 읽은 로드맵(과목 → 학기만)에 이유·학기 표를 다시 붙임 (JSON 저장소는 이미 있어서 그대로)"""
        if saved.reasons or not saved.placements:
            return saved
        tracks = [self._cat.tracks[c] for c in self._combo(job, saved.combo_key).track_codes if c in self._cat.tracks]
        courses, _ = self._composer.compose(self._repo.list_roadmap_courses(job.id), tracks)
        chosen = {c.course_id: c.reason for c in courses}
        saved.reasons = {code: chosen.get(code, "웹 보충") for code in saved.placements}
        saved.semesters = self._semesters(saved.placements, saved.reasons)
        return saved

    # ------------------------------------------------------------------
    # 트랙 선택 쪽에서 고른 (직업, 세트)의 로드맵
    #   - 그 세트가 직업 선택 쪽 조합에 있으면 → 같은 조합 로드맵 (같은 저장 자리, 재사용)
    #   - 없으면 (직업 쪽 근거가 없는 세트) → 조합을 맨 뒤 순위로 붙이고 똑같이 만듦·저장
    #   - 붙이지 못하면 (직업·트랙이 DB에 없음) → 만들기만 하고 저장 안 함 (stored=False)
    # ------------------------------------------------------------------
    def get_or_build_for_tracks(self, job: Job, track_codes: list[str]) -> ComboRoadmap:
        codes = sorted(set(track_codes))
        key = combo_key(codes)
        if any(c.key == key for c in self._store.list_combos(job.id)):
            return self.get_or_build(job, key)
        names = [self._cat.tracks[c].name for c in codes]
        combo = TrackCombo(key=key, track_codes=codes, track_names=names, score=0.0, how="트랙 선택",
                           reason=OUTSIDE_REASON, reason_by="rule",
                           kind=DEPARTMENT if len(codes) == 1 and track_kind(names[0]) == DEPARTMENT else TRACK)
        with self._lock(job.id, key):
            rank = self._store.append_combo(job.id, combo)
        if rank is not None:
            return self.get_or_build(job, key)
        roadmap = self._build(job, key, [self._cat.tracks[c] for c in codes])
        roadmap.stored = False
        return roadmap

    def build(self, job: Job, key: str) -> ComboRoadmap:
        combo = self._combo(job, key)
        return self._build(job, key, [self._cat.tracks[code] for code in combo.track_codes if code in self._cat.tracks])

    def _build(self, job: Job, key: str, tracks: list) -> ComboRoadmap:
        logger.info("[조합 로드맵] %s: %s", job.name, " + ".join(t.name for t in tracks))

        start = time.perf_counter()
        courses, prereqs = self._composer.compose(self._repo.list_roadmap_courses(job.id), tracks)
        report = _FillReport(
            duties=[d.name for d in self._repo.list_job_duties(job.id)],
            placements=dict(self._planner.plan(courses, prereqs)),
            reasons={c.course_id: c.reason for c in courses},
        )
        timings = {"compose_plan": round(time.perf_counter() - start, 2)}
        fill_start = time.perf_counter()
        if self._filler is not None:
            self._filler.fill_report(job, report)          # 7단계 (Strategy: 지금은 웹 검색 + AI)
        timings["fill"] = round(time.perf_counter() - fill_start, 2) if self._filler is not None else None
        timings["total"] = round(time.perf_counter() - start, 2)
        return ComboRoadmap(
            job_id=job.id, combo_key=key, track_names=[t.name for t in tracks],
            placements=report.placements, reasons={c: report.reasons.get(c, "") for c in report.placements},
            semesters=self._semesters(report.placements, report.reasons), fills=report.fills, timings=timings,
        )

    def _semesters(self, placements: dict[str, int], reasons: dict[str, str]) -> list[dict]:
        out = [{"semester": name, "credits": 0, "courses": []} for name in SEMESTER_NAMES]
        for code, no in sorted(placements.items(), key=lambda x: (x[1], x[0])):
            c = self._cat.courses.get(code)
            sem = out[no - 1]
            sem["courses"].append({"code": code, "name": c.name if c else code,
                                   "credit": c.credit if c else None, "reason": reasons.get(code, "")})
            sem["credits"] += (c.credit or 0) if c else 0
        return out
