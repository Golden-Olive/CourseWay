"""검색 조립 (Factory + 의존성 주입): 구현체를 만들어 끼우는 유일한 곳
- 서버(app/server/api/deps.py)와 터미널(run.py), 테스트가 같은 함수를 씀
- 바꾸고 싶은 부품(LLM, 웹 검색기, CRAG, DB 저장소, 임베딩, 검색 색인)은 인자로 넣음
"""
import logging
from collections.abc import Callable

from app.crag.interfaces import LLM, Retriever
from app.repositories.search_repository import SearchRepository

from .answer.writer import AnswerWriter
from .cache import CachedSearchService
from .handlers import (
    CourseInfoHandler, DutyInfoHandler, JobFinderHandler, JobInfoHandler, EvidenceSource, KnowledgeHandler, RoadmapHandler,
    SchoolInfoHandler, SemesterCoursesHandler, TrackCoursesHandler,
)
from .models import Intent
from .routing import HandlerRouter, build_routes
from .service import SearchService
from .sources import build_sources
from .understand.embedder import Embedder
from .understand.entity_index import SearchIndex
from .understand.intent import IntentParser

logger = logging.getLogger(__name__)


def build_search_service(
    repo: SearchRepository,
    llm: LLM,
    web: Retriever,
    pipeline_factory: Callable[[], EvidenceSource],
    cache_size: int = 200,
    embedder: Embedder | None = None,
    index: SearchIndex | None = None,
) -> CachedSearchService:
    if embedder is not None and index is not None and (embedder.model, embedder.dimensions) != (index.model, index.dimensions):
        logger.warning("    [검색] 색인(%s, %d차원)과 임베딩 설정(%s, %d차원)이 달라 임베딩 검색은 끔 → python -m app.search.index_build 다시 실행",
                       index.model, index.dimensions, embedder.model, embedder.dimensions)
        embedder = None
    sources = build_sources(repo, index, embedder)
    roadmap = RoadmapHandler(sources)
    db = {
        Intent.SEMESTER_COURSES: SemesterCoursesHandler(sources, roadmap),
        Intent.ROADMAP: roadmap,
        Intent.TRACK_COURSES: TrackCoursesHandler(sources),
        Intent.COURSE_INFO: CourseInfoHandler(sources),
        Intent.JOB_FINDER: JobFinderHandler(sources, llm),
        Intent.JOB_INFO: JobInfoHandler(sources),
        Intent.DUTY_INFO: DutyInfoHandler(sources),
    }
    router = HandlerRouter(build_routes(db, KnowledgeHandler(pipeline_factory), SchoolInfoHandler(web)))
    service = SearchService(IntentParser(llm), router, AnswerWriter(llm, lambda: sources.names.course_names),
                            courses=sources.names.course_resolver)
    return CachedSearchService(service, cache_size)
