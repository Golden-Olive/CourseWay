"""의존성 조립 (API가 쓸 구현체를 정하는 유일한 곳)

- 저장소는 app/repositories/roadmap_repository.py의 create_roadmap_repository에서 받음
  (DB 저장소가 아직 없으면 로드맵 API는 503)
- 학생·계정 저장소(/students API)는 DB(users, user_*)를 읽음 (DB 접속 정보가 없으면 503)
  데이터는 python -m app.user_import 로 미리 적재
- 로그인한 학생(get_current_student_id)은 Authorization: Bearer <JWT>로 확인 (없거나 틀리면 401, JWT_SECRET이 없으면 503)
- 과목 이수구분·설명(로드맵 API)은 backend/input/courses.json을 읽음 (파일 문제면 503)
- 직무분석 저장소(/students/job-analysis API)도 DB를 읽음 (DB 접속 정보가 없으면 503)
- 직업별 필요한 직무 저장소(/roadmap/duties API)는 DB를 읽음 (배치가 미리 저장, 표가 없으면 빈 목록)
- 비교과 추천(/extracurricular API)은 DB 저장소일 때만 (아니면 503), OpenAI 키가 없으면 사전 저장된 것만 추천
  (로그인 토큰이 있으면 그 학생의 이수 내역, 없으면 손님)
- CRAG 파이프라인은 /crag API가 처음 호출될 때 만들어짐
  (그래서 OpenAI 키가 없어도 서버는 켜지고, 로드맵 API는 동작함)
- 실시간 분석기(RoadmapBuildService)도 처음 분석할 때 실제 분석기를 만듦
- 검색(SearchService)은 /search API가 처음 호출될 때 만들어짐
  (CRAG 부분은 처음 지식그래프 질문이 올 때 그래프 파일을 읽음)
"""
from functools import lru_cache

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ...crag.pipeline import CRAGPipeline
from ...crag.run import build_pipeline
from app.auth.tokens import AuthConfigError, InvalidTokenError, decode_access_token
from app.helpers.config import COURSES_JSON
from app.repositories.job_analysis_repository import DbJobAnalysisRepository, JobAnalysisRepository
from app.repositories.roadmap_repository import RoadmapRepository, create_roadmap_repository
from app.repositories.course_catalog import CourseCatalog, JsonCourseCatalog
from app.repositories.student_repository import DbStudentRepository, StudentRepository
from app.repositories.user_account_repository import DbUserAccountRepository, UserAccountRepository
from app.repositories.user_roadmap_repository import DbUserRoadmapRepository, UserRoadmapRepository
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
def _db_engine():
    from app.repositories.roadmap_repository import create_db_engine
    return create_db_engine()


@lru_cache
def _student_repository() -> StudentRepository:
    return DbStudentRepository(_db_engine())


def get_student_repository() -> StudentRepository:
    try:
        return _student_repository()
    except RuntimeError as e:          # 예: backend/.env에 DB 접속 정보가 없음
        raise HTTPException(status_code=503, detail=str(e))


@lru_cache
def _account_repository() -> UserAccountRepository:
    return DbUserAccountRepository(_db_engine())


def get_account_repository() -> UserAccountRepository:
    try:
        return _account_repository()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@lru_cache
def _user_roadmap_repository() -> UserRoadmapRepository:
    return DbUserRoadmapRepository(_db_engine())


def get_user_roadmap_repository() -> UserRoadmapRepository:
    try:
        return _user_roadmap_repository()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


def get_user_roadmap_repository_or_none() -> UserRoadmapRepository | None:
    """유저별 기록이 없어도 되는 API용 (DB 접속 정보가 없으면 None → 기록만 안 함)"""
    try:
        return _user_roadmap_repository()
    except RuntimeError:
        return None


# ======================================================================
# 로그인한 학생
#   - Authorization: Bearer <토큰> 헤더의 JWT를 검증하고 학번을 돌려줌
#   - 헤더가 없거나, 위조·만료된 토큰이면 401 (어느 쪽인지 자세히 알려 주지 않음)
# ======================================================================
_bearer = HTTPBearer(auto_error=False)
_UNAUTHORIZED = {"WWW-Authenticate": "Bearer"}


def get_current_student_id(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="로그인이 필요합니다", headers=_UNAUTHORIZED)
    try:
        return decode_access_token(credentials.credentials)
    except InvalidTokenError:
        raise HTTPException(status_code=401, detail="로그인이 만료되었거나 올바르지 않습니다", headers=_UNAUTHORIZED)
    except AuthConfigError as e:
        raise HTTPException(status_code=503, detail=str(e))


def get_optional_student_id(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str | None:
    """로그인하지 않아도 되는 API용: 토큰이 없으면 None(손님), 있는데 틀리면 401 (get_current_student_id와 같은 규칙)"""
    if credentials is None:
        return None
    return get_current_student_id(credentials)


def ensure_own(requested_id: str, current_id: str):
    """본문으로 받은 학번이 로그인한 학생 본인이 아니면 403"""
    if requested_id != current_id:
        raise HTTPException(status_code=403, detail="본인 정보만 조회할 수 있습니다")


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
    return DbJobAnalysisRepository(_db_engine())


def get_job_analysis_repository() -> JobAnalysisRepository:
    try:
        return _job_analysis_repository()
    except RuntimeError as e:          # 예: backend/.env에 DB 접속 정보가 없음
        raise HTTPException(status_code=503, detail=str(e))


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

    from app.competency.factory import build_extracurricular_service
    engine = create_db_engine()
    return build_search_service(DBSearchRepository(engine), llm, web, pipeline_factory,
                                embedder=embedder, index=index,
                                extracurricular=build_extracurricular_service(engine, llm))   # 비교과 질문 (비교과 API와 같은 계산)


def get_search_service() -> CachedSearchService:
    try:
        return _build_search_service()
    except RuntimeError as e:          # 예: OPENAI_API_KEY 또는 DB 접속 정보가 없음
        raise HTTPException(status_code=503, detail=str(e))
