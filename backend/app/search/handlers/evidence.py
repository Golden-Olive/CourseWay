"""근거로 답하는 Handler (카드 없이 글 + 출처)
- KnowledgeHandler : CRAG (지식그래프 → 점수 낮으면 웹)
- SchoolInfoHandler: 웹 검색 (한성대 사이트 먼저)
"""
import logging
from collections.abc import Callable
from typing import Protocol

from app.crag.interfaces import Retriever
from app.crag.models import Action, CRAGEvidence, Document, Source

from ..models import HandlerResult, Route, SearchQuery, SourceRef

logger = logging.getLogger(__name__)

DOC_CHARS = 400            # 지식그래프 근거 하나당 LLM에게 넘기는 글자 수
WEB_DOC_CHARS = 1800       # 웹 근거 하나당 (요약 + 본문)


# ======================================================================
# 근거 → 결과 (CRAG, 웹 공통)
# ======================================================================
def _evidence_result(route: Route, docs: list[Document], extra: dict | None = None) -> HandlerResult:
    facts = "\n".join(
        f"[{i}] ({'지식그래프' if d.source is Source.GRAPH else '웹'}) "
        f"{d.content[:DOC_CHARS if d.source is Source.GRAPH else WEB_DOC_CHARS]}"
        for i, d in enumerate(docs, 1))
    sources = [SourceRef("graph", f"지식그래프: {d.content[:40]}") if d.source is Source.GRAPH
               else SourceRef("web", d.content[:60], d.url) for d in docs]
    return HandlerResult(route=route, facts=facts, sources=sources, evidence=True,
                         fallback_answer="찾은 근거를 아래 출처에 정리했어요.", resolved=extra or {})


# ======================================================================
# CRAG (지식그래프 → 점수 낮으면 웹)
#   - 파이프라인은 처음 쓸 때 만듦 (그래프 파일 읽기, OpenAI 키 확인)
# ======================================================================
class EvidenceSource(Protocol):
    """KnowledgeHandler가 근거를 받는 약속 (검색이 정함 → CRAG 쪽은 이 약속만 맞추면 됨, 구현은 crag_bridge.py)"""

    def collect_evidence(self, question: str) -> CRAGEvidence: ...


class KnowledgeHandler:
    ROUTE = {Action.CORRECT: Route.GRAPH, Action.AMBIGUOUS: Route.GRAPH_WEB, Action.INCORRECT: Route.WEB}

    def __init__(self, pipeline_factory: Callable[[], EvidenceSource]):
        self._factory = pipeline_factory
        self._pipeline: EvidenceSource | None = None

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        if self._pipeline is None:
            self._pipeline = self._factory()
        evidence = self._pipeline.collect_evidence(query.question)
        if not evidence.documents:
            return None
        return _evidence_result(self.ROUTE.get(evidence.action, Route.WEB), evidence.documents)


# ======================================================================
# 학교 제도 (웹 검색: 한성대 사이트 먼저, 없으면 전체 웹)
# ======================================================================
class SchoolInfoHandler:
    def __init__(self, web: Retriever):
        self._web = web

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        for q in (f"한성대학교 {query.question} site:hansung.ac.kr", f"한성대학교 {query.question}"):
            try:
                docs = self._web.retrieve(q)
            except Exception as e:
                logger.warning("    [검색] 웹 검색 실패 (%s)", e)
                docs = []
            logger.info("    [검색] 웹 검색: %s → %d개", q, len(docs))
            if docs:
                return _evidence_result(Route.WEB, docs)
        return None
