"""검색 색인 파일 (별칭 사전 + 이름 임베딩)

- 만드는 곳: app/search/index_build.py (python -m app.search.index_build, 과목·직업이 바뀌면 다시)
- 읽는 곳: 서버가 켜질 때 한 번 (파일이 없으면 None → 글자 비교만으로 동작)
- 파일: output/search_index/index.json (이름, 별칭, 모델) + vectors.npz (임베딩)
- 종류(kind): course, job, track, duty
"""
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.helpers.config import GRAPH_DIR

logger = logging.getLogger(__name__)

INDEX_DIR = GRAPH_DIR / "search_index"


def _normalize(m: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(norm == 0, 1, norm)


@dataclass
class KindIndex:
    names: list[str]
    aliases: dict[str, list[str]] = field(default_factory=dict)     # 이름 → 별칭 (줄임말, 영어 이름 등)
    name_vecs: np.ndarray | None = None                             # 이름(+별칭) 임베딩, 행 = names 순서
    desc_vecs: np.ndarray | None = None                             # 이름 + 설명 임베딩 (없으면 None)


@dataclass
class SearchIndex:
    model: str
    dimensions: int
    kinds: dict[str, KindIndex] = field(default_factory=dict)

    def kind(self, kind: str) -> KindIndex | None:
        return self.kinds.get(kind)

    # ------------------------------------------------------------------
    def save(self, directory: Path = INDEX_DIR) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        meta = {"model": self.model, "dimensions": self.dimensions,
                "kinds": {k: {"names": v.names, "aliases": v.aliases} for k, v in self.kinds.items()}}
        (directory / "index.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        arrays = {}
        for k, v in self.kinds.items():
            if v.name_vecs is not None:
                arrays[f"{k}_name"] = v.name_vecs.astype(np.float32)
            if v.desc_vecs is not None:
                arrays[f"{k}_desc"] = v.desc_vecs.astype(np.float32)
        np.savez_compressed(directory / "vectors.npz", **arrays)

    @classmethod
    def load(cls, directory: Path = INDEX_DIR) -> "SearchIndex | None":
        meta_path, vec_path = directory / "index.json", directory / "vectors.npz"
        if not meta_path.exists():
            logger.warning("    [검색] 검색 색인이 없음 → 글자 비교만 사용 (줄임말·뜻 검색을 켜려면: python -m app.search.index_build)")
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            vectors = np.load(vec_path) if vec_path.exists() else {}
            kinds = {}
            for k, v in meta["kinds"].items():
                name_vecs = _normalize(vectors[f"{k}_name"]) if f"{k}_name" in vectors else None
                desc_vecs = _normalize(vectors[f"{k}_desc"]) if f"{k}_desc" in vectors else None
                kinds[k] = KindIndex(v["names"], v.get("aliases", {}), name_vecs, desc_vecs)
            return cls(meta["model"], meta["dimensions"], kinds)
        except Exception as e:                      # 파일이 깨졌어도 서버는 켜져야 함
            logger.warning("    [검색] 검색 색인을 못 읽음 → 글자 비교만 사용 (%s)", e)
            return None
