"""근거 평가기 (CRAG의 retrieval evaluator)"""
from .interfaces import LLM
from .models import Document


# ======================================================================
# LLMRelevanceEvaluator (interfaces.Evaluator 구현)
#   - 근거 하나하나를 LLM에게 보여주고 질문과의 관련도 0~1 점수를 받음
#   - 원본 근거는 그대로 두고, 점수가 붙은 새 Document 목록을 반환
#   - LLM 응답이 이상하면 0점, 범위를 벗어나면 0~1로 맞춤
# ======================================================================
class LLMRelevanceEvaluator:
    PROMPT = (
        "질문에 답하는 데 이 근거가 얼마나 관련 있는지 0~1 사이 점수로 평가해.\n"
        "질문: {question}\n근거: {content}\n"
        '형식: {{"score": 0.0}}'
    )

    def __init__(self, llm: LLM):
        self._llm = llm

    def evaluate(self, question: str, docs: list[Document]) -> list[Document]:
        return [self._score_one(question, d) for d in docs]

    def _score_one(self, question: str, doc: Document) -> Document:
        result = self._llm.chat_json(
            self.PROMPT.format(question=question, content=doc.content)
        )
        try:
            score = float(result.get("score", 0))
        except (TypeError, ValueError):
            score = 0.0
        return doc.with_score(min(max(score, 0.0), 1.0))
