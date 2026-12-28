"""조립 (Composition Root / Factory): 실제 부품을 만들어 끼우는 유일한 곳

- 상상로드 서비스(app/roadmap/service.py)와 그 안의 부품을 여기서만 만듦
- 쓰는 곳: 서버 라우터(나중에), 테스트 화면(tests/combo_viewer.py), 미리 분석 배치(app/batch/build_links.py)
  → 셋 다 build_service() 하나로 같은 부품을 받음 (동작이 어긋나지 않음)
- LLM 객체 하나, 그래프 저장소 하나, 트랙 세트 저장소 하나를 모든 부품이 같이 씀
- 저장소: DB 저장소면 DB(job_track_matches, roadmaps), 아니면 JSON 파일 (default_combo_store)
"""
import logging

from app.crag.config import CRAGConfig
from app.crag.evaluator import LLMRelevanceEvaluator
from app.crag.graph_retriever import GraphRetriever
from app.crag.interfaces import LLM
from app.crag.llm import OpenAILLM
from app.crag.run import build_pipeline
from app.crag.web_search import DuckDuckGoRetriever
from app.repositories.db_roadmap_repository import DBRoadmapRepository
from app.repositories.db_track_combo_store import DBTrackComboStore
from app.repositories.graph_repository import GraphRepository, get_graph
from app.repositories.roadmap_repository import RoadmapRepository
from app.repositories.track_catalog import TrackCatalog, load_track_catalog
from app.repositories.track_combo_store import JsonTrackComboStore, TrackComboStore

from app.batch.base_data import BaseDataWriter
from app.batch.combo_explainer import ComboExplainer
from app.batch.combo_roadmap import ComboRoadmapBuilder
from app.batch.config import BATCH_CONFIG, RetrievalMode
from app.batch.duty_finder import CRAGDutyFinder, FallbackDutyFinder, GraphDutyFinder, RequiredUnitDutyFinder
from app.batch.duty_linker import DutyLinker, GraphEvidenceCollector
from app.batch.duty_supplement import load_supplementer
from app.batch.interfaces import DutyFinder
from app.batch.job_builder import JobRoadmapBuilder
from app.batch.job_explainer import TrackJobExplainer
from app.batch.link_extractor import LLMLinkExtractor
from app.batch.roadmap_composer import RoadmapComposer
from app.batch.roadmap_planner import RoadmapPlanner
from app.batch.semester_filler import SemesterFiller
from app.batch.track_combos import TrackComboFinder
from app.batch.track_job_flow import TrackJobRecommender
from app.batch.track_jobs import ComboJobFinder
from app.batch.track_recommender import TrackRecommender

from .service import SangsangRoadService

logger = logging.getLogger(__name__)


# ======================================================================
# [A] 직업 → 직무 조립 (스위치: RetrievalMode)
#   - GRAPH: 그래프의 직업 → 직무, 없으면 직업이 요구하는 능력단위의 직무
#   - CRAG : 그래프 후보를 CRAG 평가기로 평가 → 판정에 따라 능력단위 기준 직무로 보정
# ======================================================================
def build_duty_finder(
    mode: RetrievalMode, graph: GraphRepository, llm: LLM, config: CRAGConfig = CRAGConfig()
) -> DutyFinder:
    direct = GraphDutyFinder(graph)
    by_units = RequiredUnitDutyFinder(graph)
    if mode is RetrievalMode.CRAG:
        crag = CRAGDutyFinder(
            retriever=direct,
            evaluator=LLMRelevanceEvaluator(llm),
            corrector=by_units,
            upper=config.upper,
            lower=config.lower,
        )
        return FallbackDutyFinder(crag, direct, by_units)      # AI가 전부 버려 0개면 그래프의 NCS 매핑 그대로
    return FallbackDutyFinder(direct, by_units)


# ======================================================================
# [B] 직무 → 관련 과목 조립 (스위치: RetrievalMode)
#   - GRAPH: 그래프 근거만 모음 (평가·웹 보정 없음)
#   - CRAG : CRAG 파이프라인으로 근거 수집 (평가 → 판정 → 웹 보정)
#   - 근거 → 연결 레코드 변환(LLMLinkExtractor)은 두 방식 같음
# ======================================================================
def build_duty_linker(
    mode: RetrievalMode,
    graph: GraphRepository,
    llm: LLM,
    config: CRAGConfig = CRAGConfig(),
) -> DutyLinker:
    if mode is RetrievalMode.CRAG:
        collector = build_pipeline(config, llm=llm, graph=graph)
    else:
        collector = GraphEvidenceCollector(GraphRetriever(graph, top_k=config.graph_top_k))
    return DutyLinker(
        collector=collector,
        extractor=LLMLinkExtractor(llm=llm, graph=graph, min_relevance=config.lower,
                                   supplementer=load_supplementer(llm)),
    )


# ======================================================================
# 트랙 조합 저장소 고르기
#   - DB 저장소면 DB (job_track_matches + roadmaps job_rank), 아니면 JSON 파일 (output/track_combos)
# ======================================================================
def default_combo_store(repo: RoadmapRepository, catalog: TrackCatalog) -> TrackComboStore:
    if isinstance(repo, DBRoadmapRepository):
        return DBTrackComboStore(repo._engine, catalog, repo)
    return JsonTrackComboStore()


# ======================================================================
# 조립 (Composition Root)
#   - 실제 구현체를 만들어서 JobRoadmapBuilder에 넣어주는 유일한 곳
#   - 배치(이 파일)와 서버의 실시간 분석이 둘 다 이 함수를 사용
#   - LLM 객체 하나, 그래프 저장소 하나를 [A]와 [B]가 같이 씀
# ======================================================================
def build_job_builder(
    repo: RoadmapRepository,
    config: CRAGConfig = CRAGConfig(),
    llm: LLM | None = None,
    graph: GraphRepository | None = None,
    finder_mode: RetrievalMode | None = None,
    linker_mode: RetrievalMode | None = None,
    base_data: BaseDataWriter | None = None,
    combo_store: TrackComboStore | None = None,
) -> JobRoadmapBuilder:
    llm = llm or OpenAILLM(model=config.llm_model)
    graph = graph or get_graph()
    finder_mode = finder_mode or BATCH_CONFIG.duty_finder
    linker_mode = linker_mode or BATCH_CONFIG.duty_linker
    logger.info("[조립] [A] 직업 → 직무: %s / [B] 직무 → 과목: %s", finder_mode.value, linker_mode.value)
    try:
        catalog = load_track_catalog()
        recommender, composer = TrackRecommender(catalog, graph, top_n=2), RoadmapComposer(catalog)
        combo_finder = TrackComboFinder(catalog, graph)
        combo_store = combo_store or default_combo_store(repo, catalog)
    except FileNotFoundError as e:
        logger.warning("[조립] 트랙 파일이 없어서 로드맵에 트랙 과목을 안 채움: %s", e)
        recommender = composer = combo_finder = None
    return JobRoadmapBuilder(
        repo=repo,
        finder=build_duty_finder(finder_mode, graph, llm, config),
        linker=build_duty_linker(linker_mode, graph, llm, config),
        recommender=recommender,
        composer=composer,
        base_data=base_data,
        combo_finder=combo_finder,
        combo_explainer=ComboExplainer(llm),
        combo_store=combo_store,
    )


# ======================================================================
# 트랙 조합 로드맵 조립 (#78): 조합을 고르는 요청이 오면 그 조합의 로드맵을 만듦
#   - 직업 분석(build_job_builder)과 같은 저장소·조합 저장소를 써야 함
#   - 빈 학기 채우기(웹 검색 + LLM)도 배치와 같은 부품으로 붙임 (with_filler=False면 안 채움)
# ======================================================================
def build_combo_roadmap_builder(
    repo: RoadmapRepository,
    config: CRAGConfig = CRAGConfig(),
    llm: LLM | None = None,
    combo_store: TrackComboStore | None = None,
    with_filler: bool = True,
    base_data: BaseDataWriter | None = None,
) -> ComboRoadmapBuilder:
    catalog = load_track_catalog()
    filler = None
    if with_filler:
        filler = SemesterFiller(catalog, llm=llm or OpenAILLM(model=config.llm_model),
                                web=DuckDuckGoRetriever(max_results=config.web_max_results), model=config.llm_model)
    return ComboRoadmapBuilder(repo, catalog, combo_store or default_combo_store(repo, catalog),
                               RoadmapComposer(catalog), RoadmapPlanner(), filler, base_data)


# ======================================================================
# 트랙 선택 → 직업 추천 조립: 트랙 세트 → 직업 (직업 선택 쪽과 같은 조합) + 추천 이유 (LLM) → 저장
#   - 직업 분석·조합 로드맵과 같은 저장소·조합 저장소를 써야 함 (같은 job_track_matches 행을 반씩 씀)
#   - DB에 있는 직업만 추천 (repo.list_jobs), 직업 화면에서 뜨는 조합은 트랙 화면에서도 고를 수 있음
# ======================================================================
def build_track_job_recommender(
    repo: RoadmapRepository,
    config: CRAGConfig = CRAGConfig(),
    llm: LLM | None = None,
    graph: GraphRepository | None = None,
    combo_store: TrackComboStore | None = None,
    base_data: BaseDataWriter | None = None,
) -> TrackJobRecommender:
    catalog = load_track_catalog()
    store = combo_store or default_combo_store(repo, catalog)
    finder = ComboJobFinder(catalog, repo, store, TrackComboFinder(catalog, graph or get_graph()))
    return TrackJobRecommender(catalog, finder, TrackJobExplainer(llm or OpenAILLM(model=config.llm_model)),
                               store, base_data)


# ======================================================================
# 상상로드 서비스 (Facade) 조립: 위 부품을 전부 같은 LLM·그래프·저장소로 만들어 넣음
#   - with_filler=False: 7단계(빈 학기 채우기, 웹 + AI)를 안 함 (테스트·비용 줄이기)
#   - finder_mode, linker_mode: 없으면 app/batch/config.py의 BATCH_CONFIG
# ======================================================================
def build_service(
    repo: RoadmapRepository,
    config: CRAGConfig = CRAGConfig(),
    llm: LLM | None = None,
    graph: GraphRepository | None = None,
    finder_mode: RetrievalMode | None = None,
    linker_mode: RetrievalMode | None = None,
    base_data: BaseDataWriter | None = None,
    combo_store: TrackComboStore | None = None,
    with_filler: bool = True,
) -> SangsangRoadService:
    llm = llm or OpenAILLM(model=config.llm_model)
    graph = graph or get_graph()
    catalog = load_track_catalog()
    store = combo_store or default_combo_store(repo, catalog)
    return SangsangRoadService(
        repo=repo,
        catalog=catalog,
        job_builder=build_job_builder(repo, config, llm, graph, finder_mode, linker_mode, base_data, store),
        combo_builder=build_combo_roadmap_builder(repo, config, llm, store, with_filler, base_data),
        track_jobs=build_track_job_recommender(repo, config, llm, graph, store, base_data),
        store=store,
    )
