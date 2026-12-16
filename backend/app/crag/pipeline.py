"""Corrective RAG (CRAG) 파이프라인

흐름
1. retrieve    : 지식그래프에서 근거 검색
2. evaluate    : 근거마다 관련도 점수(0~1)를 매김
3. action 결정 : CORRECT / AMBIGUOUS / INCORRECT
   - CORRECT   : 관련도 높은 근거가 있음 → 그래프 근거만 사용
   - INCORRECT : 전부 관련 없음         → 그래프 근거 버리고 웹 검색
   - AMBIGUOUS : 애매함                 → 그래프 근거 + 웹 검색 같이 사용
4. generate    : 근거만 사용해서 답변 생성 (출처 표시)

설계
- CRAGPipeline은 인터페이스(Retriever, Evaluator, LLM)만 알고 구현체는 모름
- 구현체는 생성자로 밖에서 넣어줌 (의존성 주입) → 조립은 run.py의 build_pipeline
"""
import logging

from .config import CRAGConfig
from .interfaces import LLM, Evaluator, Retriever
from .models import Action, CRAGEvidence, CRAGResult, Document, Source

logger = logging.getLogger(__name__)


class CRAGPipeline:
    # ==================================================================
    # 생성자 (의존성 주입)
    #   - graph_retriever : 그래프 검색기 (지금은 SampleGraphRetriever)
    #   - web_retriever   : 웹 검색기 (지금은 DuckDuckGoRetriever)
    #   - evaluator       : 근거 평가기 (지금은 LLMRelevanceEvaluator)
    #   - llm             : 검색어 변환, 답변 생성에 쓰는 LLM (지금은 OpenAILLM)
    #   - config          : 판정 기준 점수 등 설정
    # ==================================================================
    def __init__(
        self,
        graph_retriever: Retriever,
        web_retriever: Retriever,
        evaluator: Evaluator,
        llm: LLM,
        config: CRAGConfig = CRAGConfig(),
    ):
        self._graph = graph_retriever
        self._web = web_retriever
        self._evaluator = evaluator
        self._llm = llm
        self._config = config

    # ==================================================================
    # [전체 실행] run
    #   - collect_evidence(1~3단계) 후 답변 생성(4단계)
    #   - 입력: 질문  /  출력: CRAGResult(action, documents, answer, web_query)
    # ==================================================================
    def run(self, question: str) -> CRAGResult:
        evidence = self.collect_evidence(question)
        logger.info("[4] 답변 생성: 근거 %d개 사용", len(evidence.documents))
        answer = self.generate(question, evidence.documents)
        logger.info("    답변: %s", answer[:200])
        return CRAGResult(
            action=evidence.action,
            documents=evidence.documents,
            answer=answer,
            web_query=evidence.web_query,
        )

    # ==================================================================
    # [1~3단계] 근거 수집 (collect_evidence)
    #   1. 그래프 검색 → 2. 근거 평가 → 3. 판정 → (필요하면 웹 검색)
    #   - 점수가 lower 미만인 그래프 근거는 버림 (정제)
    #   - 답변 글은 만들지 않음 → 배치 스크립트는 이 메서드만 사용
    #   - 입력: 질문  /  출력: CRAGEvidence(action, documents, web_query)
    # ==================================================================
    def collect_evidence(self, question: str) -> CRAGEvidence:
        logger.info("질문: %s", question)
        logger.info("[1] 그래프 검색")
        graph_docs = self._graph.retrieve(question)
        self._log_docs(graph_docs)

        logger.info("[2] 근거 평가")
        graph_docs = self._evaluator.evaluate(question, graph_docs)
        self._log_docs(graph_docs)

        action = self.decide_action(graph_docs)
        best = max((d.score or 0.0 for d in graph_docs), default=None)
        logger.info(
            "[3] 판정: %s (최고점 %s / 기준 upper %.2f, lower %.2f)",
            action.name, "없음" if best is None else f"{best:.2f}",
            self._config.upper, self._config.lower,
        )

        final_docs: list[Document] = []
        web_query = None
        if action in (Action.CORRECT, Action.AMBIGUOUS):
            kept = [d for d in graph_docs if d.score >= self._config.lower]
            logger.info("    그래프 근거 %d개 사용, lower 미만 %d개 버림", len(kept), len(graph_docs) - len(kept))
            final_docs += kept
        else:
            logger.info("    그래프 근거 %d개 전부 버림", len(graph_docs))
        if action in (Action.AMBIGUOUS, Action.INCORRECT):
            web_query = self.rewrite_query(question)
            logger.info("    웹 검색어: %s", web_query)
            web_docs = self._web.retrieve(web_query)
            self._log_docs(web_docs)
            final_docs += web_docs
        else:
            logger.info("    웹 검색 안 함")

        logger.info("    최종 근거 %d개", len(final_docs))
        return CRAGEvidence(action=action, documents=final_docs, web_query=web_query)

    # ==================================================================
    # [3단계] 판정 (decide_action)
    #   - 근거 점수 중 가장 높은 값을 기준으로 3가지 판정 중 하나를 고름
    #   - 그래프에서 아무것도 못 찾았으면 바로 INCORRECT
    #   - 입력: 점수가 붙은 근거 목록  /  출력: Action
    # ==================================================================
    def decide_action(self, docs: list[Document]) -> Action:
        if not docs:
            return Action.INCORRECT
        best = max(d.score or 0.0 for d in docs)
        if best >= self._config.upper:
            return Action.CORRECT
        if best < self._config.lower:
            return Action.INCORRECT
        return Action.AMBIGUOUS

    # ==================================================================
    # [3-1단계] 웹 검색어 변환 (rewrite_query)
    #   - 사용자 질문(문장)을 웹 검색에 잘 걸리는 키워드 한 줄로 바꿈
    #   - AMBIGUOUS, INCORRECT일 때만 호출됨
    #   - 변환에 실패하면 원래 질문을 그대로 검색어로 사용
    # ==================================================================
    def rewrite_query(self, question: str) -> str:
        result = self._llm.chat_json(
            "다음 질문을 웹 검색용 키워드 한 줄로 바꿔. 한성대학교 교과목, NCS 직무 관점으로.\n"
            f"질문: {question}\n"
            '형식: {"query": "..."}'
        )
        return result.get("query") or question

    # ==================================================================
    # [4단계] 답변 생성 (generate)
    #   - 최종 근거(그래프 + 웹)에 번호와 출처를 붙여 LLM에게 넘김
    #   - LLM은 근거 안에서만 답하고, 문장마다 [1]처럼 근거 번호를 붙임
    #   - 근거가 하나도 없으면 LLM을 호출하지 않음
    # ==================================================================
    def generate(self, question: str, docs: list[Document]) -> str:
        if not docs:
            return "근거를 찾지 못했습니다."
        context = "\n".join(
            f"[{i}] ({'그래프' if d.source is Source.GRAPH else '웹'}) {d.content}"
            for i, d in enumerate(docs, 1)
        )
        return self._llm.chat(
            "아래 근거만 사용해서 한국어로 답해. 문장마다 근거 번호를 [1]처럼 붙여.\n"
            "근거에 없는 내용은 지어내지 말고 '근거 없음'이라고 써.\n\n"
            f"질문: {question}\n\n근거:\n{context}"
        )

    # ------------------------------------------------------------------
    # 근거 목록을 로그로 출력 (점수가 있으면 점수도 같이)
    # ------------------------------------------------------------------
    @staticmethod
    def _log_docs(docs: list[Document]) -> None:
        if not docs:
            logger.info("    (결과 없음)")
        for d in docs:
            score = f"{d.score:.2f} " if d.score is not None else ""
            url = f" ({d.url})" if d.url else ""
            logger.info("    - %s%s%s", score, d.content[:100], url)
