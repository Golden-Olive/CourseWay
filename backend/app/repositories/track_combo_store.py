"""트랙 조합·조합 로드맵 저장소 (+ 트랙 선택 → 직업 추천)

- TrackComboStore: 저장소 약속 (배치·서비스는 이것만 앎)
- JsonTrackComboStore: 지금 쓰는 구현 (직업마다 JSON 파일 1개, output/track_combos/직업코드.json)
  * DB 표는 팀원이 설계 중 → schema.sql이 정해지면 같은 약속으로 DB 구현을 추가하고 조립(build_links)만 바꾸면 됨
  * 저장하는 값은 DB 표에 그대로 옮길 수 있게 평평한 구조 (조합: 트랙·점수·순위·설명·근거, 로드맵: 과목 → 학기·이유)
- 같은 직업·조합을 다시 요청하면 저장한 것을 그대로 돌려줌
- 트랙 선택 → 직업 추천: 트랙 세트마다 추천 직업 + 이유 (JSON은 output/track_combos/_tracks/세트키.json)
"""
import json
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

from app.domain.track_combo import ComboEvidence, ComboRoadmap, JobEvidence, JobMatch, TrackCombo, combo_key
from app.helpers.config import GRAPH_DIR

DEFAULT_DIR = GRAPH_DIR / "track_combos"


class TrackComboStore(Protocol):
    def has_combos(self, job_id: str) -> bool: ...
    def save_combos(self, job_id: str, combos: list[TrackCombo]) -> None: ...
    def list_combos(self, job_id: str) -> list[TrackCombo]: ...
    def get_combo_roadmap(self, job_id: str, key: str) -> ComboRoadmap | None: ...
    def save_combo_roadmap(self, roadmap: ComboRoadmap) -> None: ...
    # 직업에 저장된 조합이 아닌 세트(트랙 선택 쪽에서 고름)를 맨 뒤 순위로 붙임 → 붙인 순위 (못 붙이면 None)
    def append_combo(self, job_id: str, combo: TrackCombo) -> int | None: ...
    # 트랙 선택 → 직업 추천 (track_codes: 세트의 트랙 코드)
    def has_track_jobs(self, track_codes: list[str]) -> bool: ...
    def save_track_jobs(self, track_codes: list[str], matches: list[JobMatch]) -> None: ...
    def list_track_jobs(self, track_codes: list[str]) -> list[JobMatch]: ...


def combo_from_dict(d: dict) -> TrackCombo:
    return TrackCombo(**{**d, "evidence": [ComboEvidence(**{**e, "duties": tuple(e.get("duties") or ())})
                                           for e in d.get("evidence") or []]})


def match_from_dict(d: dict) -> JobMatch:
    return JobMatch(**{**d, "evidence": [JobEvidence(**{**e, "duties": tuple(e.get("duties") or ())})
                                         for e in d.get("evidence") or []]})


def roadmap_from_dict(d: dict) -> ComboRoadmap:
    return ComboRoadmap(**{**d, "placements": {k: int(v) for k, v in d["placements"].items()}})


class JsonTrackComboStore:
    """직업마다 파일 1개: {"combos": [...], "roadmaps": {조합 키: {...}}}"""

    def __init__(self, directory: Path = DEFAULT_DIR):
        self._dir = Path(directory)
        self._lock = threading.Lock()                   # 서버는 여러 스레드에서 동시에 부름

    def _path(self, job_id: str) -> Path:
        return self._dir / f"{job_id}.json"

    def _read(self, job_id: str) -> dict:
        path = self._path(job_id)
        if not path.exists():
            return {"combos": [], "roadmaps": {}}
        return json.loads(path.read_text(encoding="utf-8"))

    def _write(self, job_id: str, data: dict) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        tmp = self._path(job_id).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self._path(job_id))                 # 쓰다가 멈춰도 원래 파일이 깨지지 않게

    def has_combos(self, job_id: str) -> bool:
        with self._lock:
            return bool(self._read(job_id)["combos"])

    def save_combos(self, job_id: str, combos: list[TrackCombo]) -> None:
        """조합을 새로 저장 (조합이 바뀌면 예전 조합의 로드맵도 지움)"""
        with self._lock:
            self._write(job_id, {"combos": [asdict(c) for c in combos], "roadmaps": {}})

    def list_combos(self, job_id: str) -> list[TrackCombo]:
        with self._lock:
            return [combo_from_dict(d) for d in self._read(job_id)["combos"]]

    def get_combo_roadmap(self, job_id: str, key: str) -> ComboRoadmap | None:
        with self._lock:
            d = self._read(job_id)["roadmaps"].get(key)
        return roadmap_from_dict(d) if d else None

    def save_combo_roadmap(self, roadmap: ComboRoadmap) -> None:
        with self._lock:
            data = self._read(roadmap.job_id)
            data["roadmaps"][roadmap.combo_key] = asdict(roadmap)
            self._write(roadmap.job_id, data)

    def append_combo(self, job_id: str, combo: TrackCombo) -> int | None:
        with self._lock:
            data = self._read(job_id)
            if any(c["key"] == combo.key for c in data["combos"]):
                return next(c["rank"] for c in data["combos"] if c["key"] == combo.key)
            combo.rank = len(data["combos"]) + 1
            data["combos"].append(asdict(combo))
            self._write(job_id, data)
            return combo.rank

    # ---------------- 트랙 선택 → 직업 추천 ----------------
    def _set_path(self, track_codes: list[str]) -> Path:
        return self._dir / "_tracks" / f"{combo_key(track_codes)}.json"

    def has_track_jobs(self, track_codes: list[str]) -> bool:
        with self._lock:
            return self._set_path(track_codes).exists()

    def save_track_jobs(self, track_codes: list[str], matches: list[JobMatch]) -> None:
        with self._lock:
            path = self._set_path(track_codes)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps([asdict(m) for m in matches], ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)

    def list_track_jobs(self, track_codes: list[str]) -> list[JobMatch]:
        with self._lock:
            path = self._set_path(track_codes)
            if not path.exists():
                return []
            return [match_from_dict(d) for d in json.loads(path.read_text(encoding="utf-8"))]
