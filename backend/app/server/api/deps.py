"""의존성 조립 (API가 쓸 구현체를 정하는 유일한 곳)

- 저장소는 app/repositories/roadmap_repository.py의 create_roadmap_repository에서 받음
  (DB 저장소가 아직 없으면 로드맵 API는 503)
- 학생 저장소(/students API)는 backend/input/students_fake.json을 읽음 (파일 문제면 503)
- 과목 이수구분·설명(로드맵 API)은 backend/input/courses.json을 읽음 (파일 문제면 503)
- 직무분석 저장소(/students/job-analysis API)는 backend/input/job_analysis_fake.json을 읽음 (파일 문제면 503)
- 직업별 필요한 직무 저장소(/roadmap/duties API)는 DB를 읽음 (배치가 미리 저장, 표가 없으면 빈 목록)
- 비교과 추천(/extracurricular API)은 DB 저장소일 때만 (아니면 503), OpenAI 키가 없으면 사전 저장된 것만 추천
- CRAG 파이프라인은 /crag API가 처음 호출될 때 만들어짐
  (그래서 OpenAI 키가 없어도 서버는 켜지고, 로드맵 API는 동작함)
- 실시간 분석기(RoadmapBuildService)도 처음 분석할 때 실제 분석기를 만듦
- 검색(SearchService)은 /search API가 처음 호출될 때 만들어짐
  (CRAG 부분은 처음 지식그래프 질문이 올 때 그래프 파일을 읽음)
"""
from functools import lru_cache

from fastapi import Depends, HTTPException

from ...crag.pipeline import CRAGPipeline
from ...crag.run import build_pipeline
from app.helpers.config import COURSES_JSON, JOB_ANALYSIS_JSON, STUDENTS_JSON
from app.repositories.job_analysis_repository import JobAnalysisRepository, JsonJobAnalysisRepository
from app.repositories.roadmap_repository import RoadmapRepository, create_roadmap_repository
from app.repositories.course_catalog import CourseCatalog, JsonCourseCatalog
from app.repositories.student_repository import JsonStudentRepository, StudentRepository
from ..services.build_service import RoadmapBuildService
from app.search import CachedSearchService, build_search_service
from app.search.crag_bridge import build_evidence_source
from ..services.roadmap_service import RoadmapService


@lru_cache
def _repository() -> RoadmapRepository:
    return create_roadmap_repository()


def get_repository() -> RoadmapRepository:
    try:
        return _repository()
    except RuntimeError as e:          # 예: DB 저장소가 아직 연결되지 않음
        raise HTTPException(status_code=503, detail=str(e))


@lru_cache
def _student_repository() -> StudentRepository:
    return JsonStudentRepository(STUDENTS_JSON)


def get_student_repository() -> StudentRepository:
    try:
        return _student_repository()
    except (FileNotFoundError, ValueError, KeyError) as e:     # 파일이 없거나 JSON 형식이 틀림
        raise HTTPException(status_code=503, detail=f"학생 데이터를 읽을 수 없습니다: {e}")


@lru_cache
def _course_catalog() -> CourseCatalog:
    return JsonCourseCatalog(COURSES_JSON)


def get_course_catalog() -> CourseCatalog:
    try:
        return _course_catalog()
    except (FileNotFoundError, ValueError, KeyError) as e:     # 파일이 없거나 JSON 형식이 틀림
        raise HTTPException(status_code=503, detail=f"과목 데이터를 읽을 수 없습니다: {e}")


def get_course_catalog_or_none() -> CourseCatalog | None:
    """과목 설명이 없어도 되는 API용 (파일 문제면 None → 설명만 빈 글자)"""
    try:
        return _course_catalog()
    except (FileNotFoundError, ValueError, KeyError):
        return None


def get_service(
    repo: RoadmapRepository = Depends(get_repository), catalog: CourseCatalog = Depends(get_course_catalog)
) -> RoadmapService:
    return RoadmapService(repo, catalog)


@lru_cache
def _job_analysis_repository() -> JobAnalysisRepository:
    return JsonJobAnalysisRepository(JOB_ANALYSIS_JSON)


def get_job_analysis_repository() -> JobAnalysisRepository:
    try:
        return _job_analysis_repository()
    except (FileNotFoundError, ValueError, KeyError) as e:     # 파일이 없거나 JSON 형식이 틀림
        raise HTTPException(status_code=503, detail=f"직무분석 데이터를 읽을 수 없습니다: {e}")


@lru_cache
def _build_crag_pipeline() -> CRAGPipeline:
    return build_pipeline()


def get_crag_pipeline() -> CRAGPipeline:
    try:
        return _build_crag_pipeline()
    except RuntimeError as e:          # 예: backend/.env에 OPENAI_API_KEY가 없음
        raise HTTPException(status_code=503, detail=str(e))


# ======================================================================
# 상상로드 서비스 (app/roadmap/service.py)
#   - 저장소 하나당 1개만 만듦 (lru_cache) → 서버 전체가 같은 서비스·같은 잠금·같은 저장소를 씀
#   - 처음 쓸 때 만듦 (OpenAI 키가 없어도 서버는 켜지게, 만들 수 없으면 503)
#   - 조립은 테스트 화면·미리 분석 배치와 같은 함수 build_service
# ======================================================================
@lru_cache
def _sangsang_service_for(repo: RoadmapRepository):
    from ...batch.base_data import BaseDataWriter
    from ...batch.course_summarizer import CourseSummarizer
    from ...roadmap.factory import build_service   # 순환 import 방지로 여기서 import
    return build_service(repo, base_data=BaseDataWriter(summarizer=CourseSummarizer()))


def get_sangsang_service(repo: RoadmapRepository = Depends(get_repository)):
    try:
        return _sangsang_service_for(repo)
    except (RuntimeError, FileNotFoundError, KeyError, ValueError) as e:   # 예: OpenAI 키·그래프 파일·트랙 파일 없음
        raise HTTPException(status_code=503, detail=f"상상로드 서비스를 준비할 수 없습니다: {e}")


def get_sangsang_maker(repo: RoadmapRepository = Depends(get_repository)):
    """서비스를 바로 만들지 않고 필요할 때 만드는 함수를 줌 (기존 GET /roadmap이 1위 로드맵이 없을 때만 씀)"""
    return lambda: _sangsang_service_for(repo)


# ======================================================================
# 실시간 분석 상태 (분석 중 / 끝남 / 실패)
#   - 저장소 하나당 1개만 만듦 (lru_cache) → 서버 전체가 "분석 중" 상태를 공유
#   - 실제 분석은 상상로드 서비스의 analyze_job (같은 직업 동시 분석은 서비스가 한 번만 함)
# ======================================================================
@lru_cache
def _build_service_for(repo: RoadmapRepository) -> RoadmapBuildService:
    from types import SimpleNamespace
    return RoadmapBuildService(repo, builder_factory=lambda: SimpleNamespace(ensure=_sangsang_service_for(repo).analyze_job))


def get_build_service(repo: RoadmapRepository = Depends(get_repository)) -> RoadmapBuildService:
    return _build_service_for(repo)


# ======================================================================
# 비교과 추천 (app/competency/service.py)
#   - 저장소 하나당 1개만 만듦 (lru_cache) → 같은 직업·프로그램을 동시에 두 번 계산하지 않음
#   - DB 저장소의 엔진을 같이 씀 (DB가 아니면 503)
# ======================================================================
@lru_cache
def _extracurricular_for(repo: RoadmapRepository):
    from ...competency.factory import build_extracurricular_service
    engine = getattr(repo, "_engine", None)
    if engine is None:
        raise RuntimeError("DB 저장소가 아니라 비교과 추천을 쓸 수 없습니다")
    return build_extracurricular_service(engine)


def get_extracurricular_service(repo: RoadmapRepository = Depends(get_repository)):
    try:
        return _extracurricular_for(repo)
    except (RuntimeError, FileNotFoundError, KeyError, ValueError) as e:
        raise HTTPException(status_code=503, detail=f"비교과 추천을 준비할 수 없습니다: {e}")


# ======================================================================
# 검색
#   - 저장소: DB (검색용 읽기 저장소)
#   - CRAG: 평가를 한 번에 묶는 평가기(BatchRelevanceEvaluator)로 따로 조립 (배치는 기존 평가기 그대로)
#   - 서버 전체에서 1개만 만듦 → 같은 질문 답 저장(캐시)을 공유
# ======================================================================
@lru_cache
def _build_search_service() -> CachedSearchService:
    from ...crag.config import CRAGConfig
    from ...crag.llm import OpenAILLM
    from ...crag.web_search import DuckDuckGoRetriever
    from app.repositories.db_search_repository import DBSearchRepository
    from app.repositories.graph_repository import get_graph
    from app.repositories.roadmap_repository import create_db_engine

    from app.search.understand.embedder import OpenAIEmbedder
    from app.search.understand.entity_index import SearchIndex

    config = CRAGConfig()
    llm = OpenAILLM(model=config.llm_model)
    index = SearchIndex.load()              # 별칭 사전 + 이름 임베딩 (없으면 글자 비교만)
    embedder = None
    if index is not None:
        try:
            embedder = OpenAIEmbedder(model=index.model, dimensions=index.dimensions)
        except RuntimeError:                # 키가 없으면 임베딩만 끔 (LLM은 위에서 이미 키를 확인함)
            pass
    web = DuckDuckGoRetriever(max_results=config.web_max_results)

    def pipeline_factory():                 # 검색용 CRAG는 search/crag_bridge.py가 조립 (배치와 코드 분리)
        return build_evidence_source(get_graph(), llm, web, config)

    return build_search_service(DBSearchRepository(create_db_engine()), llm, web, pipeline_factory,
                                embedder=embedder, index=index)


def get_search_service() -> CachedSearchService:
    try:
        return _build_search_service()
    except RuntimeError as e:          # 예: OPENAI_API_KEY 또는 DB 접속 정보가 없음
        raise HTTPException(status_code=503, detail=str(e))
