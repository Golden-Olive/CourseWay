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


# ======================================================================
# BatchRelevanceEvaluator (interfaces.Evaluator 구현)
#   - 근거 전체를 한 번에 보여주고 점수 목록을 받음 → LLM 호출 1번 (검색처럼 빨라야 할 때)
#   - 근거 하나당 앞 CONTENT_CHARS자만 넘김
#   - 점수 개수가 모자라면 모자란 근거는 0점
# ======================================================================
class BatchRelevanceEvaluator:
    PROMPT = (
        "질문에 답하는 데 각 근거가 얼마나 관련 있는지 0~1 사이 점수로 평가해.\n"
        "질문: {question}\n근거:\n{docs}\n"
        '형식: {{"scores": [0.0]}} (근거 번호 순서대로 {count}개)'
    )
    CONTENT_CHARS = 300

    def __init__(self, llm: LLM):
        self._llm = llm

    def evaluate(self, question: str, docs: list[Document]) -> list[Document]:
        if not docs:
            return []
        lines = "\n".join(f"[{i}] {d.content[:self.CONTENT_CHARS]}" for i, d in enumerate(docs, 1))
        result = self._llm.chat_json(self.PROMPT.format(question=question, docs=lines, count=len(docs)))
        raw = result.get("scores") if isinstance(result.get("scores"), list) else []
        out = []
        for i, d in enumerate(docs):
            try:
                score = float(raw[i]) if i < len(raw) else 0.0
            except (TypeError, ValueError):
                score = 0.0
            out.append(d.with_score(min(max(score, 0.0), 1.0)))
        return out
