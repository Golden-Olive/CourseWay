"""검색 조립 (Factory + 의존성 주입): 구현체를 만들어 끼우는 유일한 곳
- 서버(app/server/api/deps.py)와 터미널(run.py), 테스트가 같은 함수를 씀
- 바꾸고 싶은 부품(LLM, 웹 검색기, CRAG, DB 저장소)은 인자로 넣음
"""
from collections.abc import Callable

from app.crag.interfaces import LLM, Retriever
from app.crag.pipeline import CRAGPipeline
from app.repositories.search_repository import SearchRepository

from .answer.writer import AnswerWriter
from .cache import CachedSearchService
from .handlers import (
    CourseInfoHandler, DutyInfoHandler, JobFinderHandler, JobInfoHandler, KnowledgeHandler, RoadmapHandler,
    SchoolInfoHandler, SemesterCoursesHandler, TrackCoursesHandler,
)
from .models import Intent
from .routing import HandlerRouter, build_routes
from .service import SearchService
from .sources import build_sources
from .understand.intent import IntentParser


def build_search_service(
    repo: SearchRepository,
    llm: LLM,
    web: Retriever,
    pipeline_factory: Callable[[], CRAGPipeline],
    cache_size: int = 200,
) -> CachedSearchService:
    sources = build_sources(repo)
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
    service = SearchService(IntentParser(llm), router, AnswerWriter(llm, lambda: sources.names.course_names))
    return CachedSearchService(service, cache_size)
