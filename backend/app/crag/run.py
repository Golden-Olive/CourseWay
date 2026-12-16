"""터미널에서 CRAG 테스트

backend 폴더에서 실행:
    python -m app.crag.run "백엔드 개발자가 되려면 어떤 과목을 들어야 해?"
인자 없이 실행하면 질문을 입력받음
"""
import logging
import sys

from .config import CRAGConfig
from .evaluator import LLMRelevanceEvaluator
from .graph_retriever import SampleGraphRetriever
from .interfaces import LLM
from .llm import OpenAILLM
from .pipeline import CRAGPipeline
from .web_search import DuckDuckGoRetriever


# ======================================================================
# 파이프라인 조립 (Composition Root)
#   - 실제 구현체를 만들어서 CRAGPipeline에 넣어주는 유일한 곳
#   - Neo4j로 바꿀 때는 SampleGraphRetriever 자리만 Neo4jRetriever로 교체
#   - FastAPI에서도 이 함수를 그대로 가져다 쓰면 됨
#   - llm을 넘기면 그 LLM을 같이 씀 (배치에서 LLM 객체 하나를 공유할 때)
# ======================================================================
def build_pipeline(config: CRAGConfig = CRAGConfig(), llm: LLM | None = None) -> CRAGPipeline:
    llm = llm or OpenAILLM(model=config.llm_model)
    return CRAGPipeline(
        graph_retriever=SampleGraphRetriever(top_k=config.graph_top_k),
        web_retriever=DuckDuckGoRetriever(max_results=config.web_max_results),
        evaluator=LLMRelevanceEvaluator(llm),
        llm=llm,
        config=config,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    question = " ".join(sys.argv[1:]) or input("질문: ")
    result = build_pipeline().run(question)
    print(f"\n판정: {result.action.name}\n\n{result.answer}")
