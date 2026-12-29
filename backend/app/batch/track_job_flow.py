"""트랙 선택 → 직업 추천 (+ 이유, 저장·재사용). 직업을 고른 뒤 로드맵은 상상로드 서비스(get_set_roadmap)가 함

직업 선택 흐름                                  트랙 선택 흐름 (이 파일)
1. 직업 → 직무 → 과목 (CRAG, 약 45초)            1. 트랙 세트 → 과목 → 직무 → 직업 (그래프, LLM 없음, 빠름)
2. 트랙 세트 전부 + 이유 (LLM) → 저장            2. 추천 직업 전부 + 이유 (LLM) → 저장 (같은 job_track_matches 행의 반대쪽 칸)
3. 세트를 고르면 → 로드맵 (만들고 저장)          3. 직업을 고르면 → 그 직업 분석(1과 같음, 했으면 재사용)
                                                   → (그 직업, 고른 세트) 로드맵 = 직업 선택 쪽과 같은 저장 자리
- 이미 추천한 세트면 저장한 추천·이유를 그대로 씀 (LLM 비용 없음, 근거만 그래프로 다시 계산)
- 로드맵 과목은 직업 선택 쪽과 같이 그 직업의 CRAG 분석 결과 + 고른 트랙으로 만듦 → 어느 쪽에서 와도 같은 로드맵
"""
import logging
import time
from dataclasses import dataclass, field

from app.domain.track_combo import JobMatch
from app.repositories.track_catalog import TrackCatalog
from app.repositories.track_combo_store import TrackComboStore

from .base_data import BaseDataWriter
from .job_explainer import TrackJobExplainer
from .track_jobs import TrackJobFinder

logger = logging.getLogger(__name__)


@dataclass
class TrackJobReport:
    track_codes: list[str]
    track_names: list[str]
    matches: list[JobMatch] = field(default_factory=list)   # 추천 직업 (점수순, 이유 포함)
    cached: bool = False                                     # 저장한 추천을 그대로 씀
    timings: dict[str, float | None] = field(default_factory=dict)
    #   find: 직업 찾기(그래프) / explain: 추천 이유(AI, 재사용이면 None) / total


class TrackJobRecommender:
    def __init__(self, catalog: TrackCatalog, finder: TrackJobFinder, explainer: TrackJobExplainer,
                 store: TrackComboStore, base_data: BaseDataWriter | None = None):
        self._cat = catalog
        self._finder = finder
        self._explainer = explainer
        self._store = store
        self._base_data = base_data          # DB 저장소일 때만 (저장 직전에 세트 트랙이 DB tracks에 있는지 확인)

    def check(self, track_codes: list[str]) -> list[str]:
        """세트 규칙 확인 (트랙 2개 또는 학과 1개) → 정렬한 코드. 안 맞으면 TrackSelectionError"""
        return self._finder.check(track_codes)

    def recommend(self, track_codes: list[str]) -> TrackJobReport:
        """세트 확인 → (저장한 것 있으면 그대로) 직업 찾기 → 이유 → 저장. 규칙에 안 맞으면 TrackSelectionError"""
        codes = self._finder.check(track_codes)
        names = [self._cat.tracks[c].name for c in codes]
        report = TrackJobReport(track_codes=codes, track_names=names)
        started = time.perf_counter()
        logger.info("[트랙 선택] %s", " + ".join(names))

        found = self._finder.find(codes)
        report.timings["find"] = round(time.perf_counter() - started, 2)
        saved = self._store.list_track_jobs(codes) if self._store.has_track_jobs(codes) else []
        reasons = {m.job_id: m for m in saved if m.reason}
        for m in found:
            if m.job_id in reasons:
                m.reason, m.reason_by = reasons[m.job_id].reason, reasons[m.job_id].reason_by or "saved"
        new = [m for m in found if m.job_id not in reasons]
        report.matches = found
        report.cached = bool(saved) and not new
        report.timings["explain"] = None
        if new:
            start = time.perf_counter()
            self._explainer.explain(names, new)
            report.timings["explain"] = round(time.perf_counter() - start, 2)
        else:
            logger.info("  추천 이유는 저장한 것 그대로 씀")
        if new or [m.job_id for m in saved] != [m.job_id for m in found]:
            if self._base_data is not None:
                self._base_data.ensure(track_names=names)
            self._store.save_track_jobs(codes, found)
        report.timings["total"] = round(time.perf_counter() - started, 2)
        return report
