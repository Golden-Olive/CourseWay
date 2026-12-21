"""DB 이름 목록 (직업·트랙·과목·직무) + 이름 맞추기
- DB에서 한 번만 읽어 둠 (서버를 다시 켜면 새로 읽음)
- 이름 찾기는 understand/entity_search.py (글자 + 별칭 + 임베딩, 과목은 묶음도 찾음)
"""
from functools import cached_property

from app.repositories.search_repository import JobRow, SearchRepository

from ..understand.embedder import Embedder
from ..understand.entity_index import SearchIndex
from ..understand.entity_search import EntityResolver


class NameDirectory:
    def __init__(self, repo: SearchRepository, index: SearchIndex | None = None, embedder: Embedder | None = None):
        self.repo = repo
        self._index = index            # 별칭 사전 + 임베딩 (없으면 글자 비교만)
        self._embedder = embedder

    def _resolver(self, kind: str, names: list[str], group_ok: bool = False) -> EntityResolver:
        return EntityResolver(names, group_ok=group_ok, index=self._index.kind(kind) if self._index else None,
                              embedder=self._embedder)

    @cached_property
    def jobs(self) -> dict[str, JobRow]:
        return {j.name: j for j in self.repo.list_jobs()}

    @cached_property
    def job_duties(self) -> dict[str, list[str]]:
        return self.repo.job_duty_map()

    @cached_property
    def job_resolver(self) -> EntityResolver:
        return self._resolver("job", list(self.jobs))

    @cached_property
    def track_resolver(self) -> EntityResolver:
        return self._resolver("track", self.repo.list_track_names())

    @cached_property
    def course_resolver(self) -> EntityResolver:
        return self._resolver("course", self.repo.list_course_names(), group_ok=True)   # 같은 말이 들어간 과목은 묶음으로

    @cached_property
    def course_names(self) -> set[str]:
        return set(self.course_resolver.names)

    @cached_property
    def duty_resolver(self) -> EntityResolver:
        return self._resolver("duty", self.repo.list_duty_names())
