"""배치 실행 진입점: 직업마다 로드맵 데이터를 미리 만들어 둠

흐름: 직업 → [A] 직무 목록 → 직무마다 [B] 관련 과목 → 저장 (job_duties, duty_courses)
      → 기본 로드맵 저장 (roadmaps, roadmap_courses, job_tracks)
* 저장 직전에 결과가 가리키는 직무·과목·트랙만 파일에서 읽어서 DB에 넣음 (base_data.BaseDataWriter)
* 직업 목록(jobs)은 먼저 python -m app.job_import 로 넣어 둬야 함

backend 폴더에서 실행:
    python -m app.batch.build_links                         # 전체 직업
    python -m app.batch.build_links --job "인공지능 개발자"   # 직업 1개
    python -m app.batch.build_links --graph-only             # 지금 그래프에 있는 직업만 (시험 그래프로 테스트할 때)
    python -m app.batch.build_links --sample 5               # 그래프에 있는 직업 중 랜덤 5개
    python -m app.batch.build_links --sample 5 --seed 42     # 같은 5개를 다시 뽑고 싶을 때
    python -m app.batch.build_links --yes                    # 빈 학기 채우기 전에 묻지 않음
    python -m app.batch.build_links --no-fill                # 빈 학기 채우기를 안 함
    python -m app.batch.build_links --out-dir output/roadmap2  # 결과 폴더 바꾸기 (기본: output/roadmap)
    python -m app.batch.build_links --finder crag            # [A]를 CRAG 방식으로 (설정 대신 이번만)
    python -m app.batch.build_links --linker graph           # [B]를 그래프만으로 (설정 대신 이번만)

이미 분석된 직업·직무는 건너뛰므로 여러 번 실행해도 됨
전부 저장한 뒤 학점이 적은 학기(9학점 미만)를 웹 검색 + LLM으로 채움 (예상 비용을 보여 주고 y/N, semester_filler.py)
끝나면 결과를 output/roadmap/직업이름.json에 직업마다 저장 (직업 → 직무 → 과목 + 기본 로드맵)
"""
import argparse
import logging
import random
from pathlib import Path

from app.crag.config import CRAGConfig
from app.crag.evaluator import LLMRelevanceEvaluator
from app.crag.graph_retriever import GraphRetriever
from app.crag.interfaces import LLM
from app.crag.llm import OpenAILLM
from app.crag.run import build_pipeline
from app.crag.web_search import DuckDuckGoRetriever
from app.repositories.graph_repository import GraphRepository, NodeType, get_graph
from app.repositories.roadmap_repository import RoadmapRepository, create_roadmap_repository
from app.repositories.track_catalog import load_track_catalog

from .base_data import BaseDataWriter
from .course_summarizer import CourseSummarizer
from .config import BATCH_CONFIG, RetrievalMode
from .duty_finder import CRAGDutyFinder, FallbackDutyFinder, GraphDutyFinder, RequiredUnitDutyFinder
from .duty_linker import DutyLinker, GraphEvidenceCollector
from .interfaces import DutyFinder
from .job_builder import JobRoadmapBuilder
from .link_extractor import LLMLinkExtractor
from .result_writer import DEFAULT_RESULT_DIR, write_result
from .semester_filler import SemesterFiller, fill_empty_semesters
from .roadmap_composer import RoadmapComposer
from .track_recommender import TrackRecommender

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
        return CRAGDutyFinder(
            retriever=direct,
            evaluator=LLMRelevanceEvaluator(llm),
            corrector=by_units,
            upper=config.upper,
            lower=config.lower,
        )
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
        extractor=LLMLinkExtractor(llm=llm, graph=graph, min_relevance=config.lower),
    )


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
) -> JobRoadmapBuilder:
    llm = llm or OpenAILLM(model=config.llm_model)
    graph = graph or get_graph()
    finder_mode = finder_mode or BATCH_CONFIG.duty_finder
    linker_mode = linker_mode or BATCH_CONFIG.duty_linker
    logger.info("[조립] [A] 직업 → 직무: %s / [B] 직무 → 과목: %s", finder_mode.value, linker_mode.value)
    try:
        catalog = load_track_catalog()
        recommender, composer = TrackRecommender(catalog, graph, top_n=2), RoadmapComposer(catalog)
    except FileNotFoundError as e:
        logger.warning("[조립] 트랙 파일이 없어서 로드맵에 트랙 과목을 안 채움: %s", e)
        recommender = composer = None
    return JobRoadmapBuilder(
        repo=repo,
        finder=build_duty_finder(finder_mode, graph, llm, config),
        linker=build_duty_linker(linker_mode, graph, llm, config),
        recommender=recommender,
        composer=composer,
        base_data=base_data,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="직업별 로드맵 데이터 미리 만들기")
    parser.add_argument("--job", help="직업 1개만 (예: 인공지능 개발자)")
    parser.add_argument(
        "--graph-only", action="store_true",
        help="지금 읽은 그래프에 있는 직업만 (시험 그래프로 테스트할 때)",
    )
    parser.add_argument(
        "--sample", type=int, metavar="N",
        help="그래프에 있는 직업 중 랜덤 N개만 (--graph-only 포함)",
    )
    parser.add_argument(
        "--seed", type=int,
        help="--sample의 랜덤 시드 (같은 시드 = 같은 직업, 없으면 매번 다름)",
    )
    parser.add_argument(
        "--out-dir", type=Path, default=DEFAULT_RESULT_DIR,
        help="직업별 결과 JSON을 저장할 폴더 (기본: backend/output/roadmap)",
    )
    parser.add_argument(
        "--finder", choices=[m.value for m in RetrievalMode],
        help="[A] 방식 (없으면 app/batch/config.py의 BATCH_CONFIG 값)",
    )
    parser.add_argument(
        "--linker", choices=[m.value for m in RetrievalMode],
        help="[B] 방식 (없으면 app/batch/config.py의 BATCH_CONFIG 값)",
    )
    parser.add_argument("--yes", action="store_true", help="빈 학기 채우기 전에 확인 질문(y/N)을 하지 않음")
    parser.add_argument("--no-fill", action="store_true", help="빈 학기 채우기를 하지 않음")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    repo = create_roadmap_repository()               # 서버와 같은 저장소 사용
    if not repo.list_jobs():
        logger.warning("DB에 직업이 없습니다. 먼저 python -m app.job_import 를 실행하세요")
        return
    jobs = repo.list_jobs()
    if args.job:
        jobs = [j for j in jobs if j.name == args.job]
        if not jobs:
            logger.warning("직업을 찾을 수 없습니다: %s", args.job)
            return
    if args.graph_only or args.sample:
        graph_jobs = {n.id.split(":", 1)[-1] for n in get_graph().nodes.values() if n.type == NodeType.JOB}
        jobs = [j for j in jobs if j.id in graph_jobs]
        logger.info("그래프에 있는 직업만: %d개", len(jobs))
    if args.sample:
        jobs = random.Random(args.seed).sample(jobs, min(args.sample, len(jobs)))
        logger.info("랜덤 %d개 (시드 %s): %s", len(jobs), args.seed, [j.name for j in jobs])

    finder_mode = RetrievalMode(args.finder) if args.finder else BATCH_CONFIG.duty_finder
    linker_mode = RetrievalMode(args.linker) if args.linker else BATCH_CONFIG.duty_linker
    base_data = BaseDataWriter(summarizer=CourseSummarizer())
    builder = build_job_builder(repo, finder_mode=finder_mode, linker_mode=linker_mode, base_data=base_data)
    reports = [builder.ensure(job) for job in jobs]

    if not args.no_fill:
        try:
            catalog = load_track_catalog()
        except FileNotFoundError:
            catalog = None
        if catalog is not None:
            config = CRAGConfig()
            filler = SemesterFiller(catalog, llm=OpenAILLM(model=config.llm_model),
                                    web=DuckDuckGoRetriever(max_results=config.web_max_results), model=config.llm_model)

            def save(job, placements, added):
                base_data.ensure(course_codes=added)
                repo.save_job_roadmap(job.id, placements)

            fill_empty_semesters(jobs, reports, filler, save, yes=args.yes)
    logger.info("=== 전체 결과 ===")
    for r in reports:
        state = "이미 있음" if r.cached else ("완료" if r.done else "일부 실패")
        logger.info("  %s: %s (직무 %d, 새로 분석 %d, 재사용 %d, 실패 %d)",
                    r.job, state, len(r.duties), len(r.processed), len(r.reused), len(r.failed))

    write_result(
        repo, jobs, reports,
        meta={"finder": finder_mode.value, "linker": linker_mode.value, "graph": get_graph().source},
        out_dir=args.out_dir,
    )


if __name__ == "__main__":
    main()
