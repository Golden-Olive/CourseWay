"""검색이 쓰는 데이터 창구 모음
- repo  : DB (SearchRepository) — 기준 데이터
- names : DB 이름 목록 + 이름 맞추기
- graph : 지식그래프 (DB 빈 칸 보충, DB에 없는 과목)
- ncs   : NCS 파일 (직무 능력단위)
handlers는 이 묶음 하나만 받음 (생성자 인자가 늘어나지 않게)
"""
from dataclasses import dataclass, field

from app.repositories.search_repository import SearchRepository

from ..understand.embedder import Embedder
from ..understand.entity_index import SearchIndex
from .graph_lookup import GraphLookup
from .names import NameDirectory
from .ncs import NcsLookup


@dataclass
class SearchSources:
    repo: SearchRepository
    names: NameDirectory
    graph: GraphLookup = field(default_factory=GraphLookup)
    ncs: NcsLookup = field(default_factory=NcsLookup)


def build_sources(repo: SearchRepository, index: SearchIndex | None = None, embedder: Embedder | None = None) -> SearchSources:
    return SearchSources(repo=repo, names=NameDirectory(repo, index, embedder))
