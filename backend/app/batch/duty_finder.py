"""[A] 직업 → 직무(NCS 세분류) 목록 찾기

- GraphDutyFinder        : 그래프의 직업 → 직무 관계(IN_SEGMENT)로 찾기, LLM 비용 0
- RequiredUnitDutyFinder : 직업이 요구하는 능력단위가 속한 직무로 찾기 (직업 → 능력단위 ← 직무)
- FallbackDutyFinder     : 앞의 것이 비면 다음 것으로
- CRAGDutyFinder         : 위 결과를 CRAG처럼 평가·보정 (켜고 끄기는 app/batch/config.py)
"""
import logging

from app.crag.interfaces import Evaluator
from app.crag.models import Document, Source
from app.domain.models import Duty, Job
from app.repositories.graph_repository import GraphRepository

from .interfaces import DutyFinder

logger = logging.getLogger(__name__)


def _show(duties: list[Duty]) -> list[str]:
    """로그용: 직무 이름(연관 점수)"""
    return [f"{d.name}({d.relevance})" for d in duties]


# ======================================================================
# GraphDutyFinder: 직업 -[IN_SEGMENT]-> 직무
# ======================================================================
class GraphDutyFinder:
    def __init__(self, graph: GraphRepository):
        self._graph = graph

    def find_duties(self, job: Job) -> list[Duty]:
        duties = [
            Duty(id=code, name=name, relevance=self._graph.job_duty_relevance(job.name, code))
            for code, name in self._graph.duties_of_job(job.name)
        ]
        logger.info("  [A] 그래프로 직무 찾기 (직업 → 직무) → %d개 %s", len(duties), _show(duties))
        return duties


# ======================================================================
# RequiredUnitDutyFinder: 직업 -[REQUIRES]-> 능력단위 <-[INCLUDES]- 직무
#   - 직업 → 직무 관계가 없을 때, 또는 CRAG 보정에서 후보를 넓힐 때 사용
# ======================================================================
class RequiredUnitDutyFinder:
    def __init__(self, graph: GraphRepository):
        self._graph = graph

    def find_duties(self, job: Job) -> list[Duty]:
        duties = [
            Duty(id=code, name=name, relevance=self._graph.job_duty_relevance(job.name, code))
            for code, name in self._graph.duties_of_required_units(job.name)
        ]
        logger.info("  [A] 능력단위로 직무 찾기 (직업 → 능력단위 ← 직무) → %d개 %s", len(duties), _show(duties))
        return duties


# ======================================================================
# FallbackDutyFinder: 등록된 순서대로 시도하고, 결과가 처음으로 나오는 것을 사용
# ======================================================================
class FallbackDutyFinder:
    def __init__(self, *finders: DutyFinder):
        self._finders = finders

    def find_duties(self, job: Job) -> list[Duty]:
        for finder in self._finders:
            duties = finder.find_duties(job)
            if duties:
                return duties
            logger.info("    %s 결과 없음 → 다음 방법으로", type(finder).__name__)
        return []


# ======================================================================
# CRAGDutyFinder: [A]에 CRAG 방식 적용 (Decorator 패턴)
#   - CRAG와 같은 평가기(Evaluator)와 같은 기준 점수(CRAGConfig upper/lower)를 사용
#
#   1. 검색: retriever로 직무 후보를 꺼냄 (보통 GraphDutyFinder)
#   2. 평가: 후보 직무마다 "이 직업에 필요한 직무인가" 점수 0~1
#   3. 판정·보정
#      - 최고점 ≥ upper (CORRECT)   → lower 이상인 후보만 사용
#      - 최고점 < lower (INCORRECT) → 후보를 버리고 corrector 결과 사용
#      - 그 사이 (AMBIGUOUS)        → lower 이상인 후보 + corrector 결과를 합침
#   4. 결과: 점수 높은 순으로 반환
# ======================================================================
class CRAGDutyFinder:
    QUESTION = '"{job}" 직업을 하려면 이 NCS 직무(세분류)가 필요한가?'

    def __init__(
        self,
        retriever: DutyFinder,
        evaluator: Evaluator,
        corrector: DutyFinder,
        upper: float = 0.7,
        lower: float = 0.3,
    ):
        self._retriever = retriever
        self._evaluator = evaluator
        self._corrector = corrector
        self._upper = upper
        self._lower = lower

    def find_duties(self, job: Job) -> list[Duty]:
        logger.info("  [A-CRAG] %s", job.name)
        candidates = self._retriever.find_duties(job)
        scored = self._evaluate(job, candidates)
        kept = [(d, s) for d, s in scored if s >= self._lower]
        best = max((s for _, s in scored), default=0.0)
        logger.info("    [평가] %s", ", ".join(f"{d.name} {s:.2f}" for d, s in scored) or "후보 없음")

        if best >= self._upper:
            logger.info("    [판정] CORRECT (최고 %.2f ≥ %.2f) → 후보 %d개 사용, %d개 버림",
                        best, self._upper, len(kept), len(scored) - len(kept))
            result = kept
        elif best < self._lower:
            logger.info("    [판정] INCORRECT (최고 %.2f < %.2f) → 후보 버리고 보정", best, self._lower)
            result = self._correct(job, [])
        else:
            logger.info("    [판정] AMBIGUOUS → 후보 %d개 + 보정 결과", len(kept))
            result = self._correct(job, kept)

        result.sort(key=lambda ds: -ds[1])
        duties = [d for d, _ in result]
        logger.info("  [A-CRAG] 결과 %d개 %s", len(duties), [d.name for d in duties])
        return duties

    def _evaluate(self, job: Job, duties: list[Duty]) -> list[tuple[Duty, float]]:
        if not duties:
            return []
        docs = [Document(source=Source.GRAPH, content=f"NCS 직무(세분류) {d.name}") for d in duties]
        scored = self._evaluator.evaluate(self.QUESTION.format(job=job.name), docs)
        return [(d, doc.score or 0.0) for d, doc in zip(duties, scored)]

    def _correct(self, job: Job, kept: list[tuple[Duty, float]]) -> list[tuple[Duty, float]]:
        have = {d.id for d, _ in kept}
        extra = [d for d in self._corrector.find_duties(job) if d.id not in have]
        logger.info("    [보정] %s로 %d개 추가", type(self._corrector).__name__, len(extra))
        return kept + [(d, self._lower) for d in extra]
