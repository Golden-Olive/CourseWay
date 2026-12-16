"""인터페이스 (Strategy 패턴)

파이프라인은 아래 인터페이스만 알고, 실제 구현은 밖에서 넣어줌 (의존성 주입)
- 검색기를 Neo4j로 바꿀 때: Retriever를 구현한 클래스만 새로 만들면 됨
- 테스트할 때: 테스트용 구현을 넣으면 됨
"""
from typing import Protocol

from .models import Document


# ======================================================================
# LLM: 텍스트 생성 / JSON 생성
# ======================================================================
class LLM(Protocol):
    def chat(self, prompt: str, system: str = "You are a helpful assistant.") -> str: ...

    def chat_json(self, prompt: str) -> dict: ...


# ======================================================================
# Retriever: 질문(또는 검색어)으로 근거 목록을 가져옴
#   - 구현체: SampleGraphRetriever(그래프), DuckDuckGoRetriever(웹)
# ======================================================================
class Retriever(Protocol):
    def retrieve(self, query: str) -> list[Document]: ...


# ======================================================================
# Evaluator: 근거마다 관련도 점수(0~1)를 붙여서 새 목록으로 반환
#   - 구현체: LLMRelevanceEvaluator
# ======================================================================
class Evaluator(Protocol):
    def evaluate(self, question: str, docs: list[Document]) -> list[Document]: ...
