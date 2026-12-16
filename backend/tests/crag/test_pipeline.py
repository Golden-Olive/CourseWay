"""CRAG 파이프라인 단위 테스트 (테스트용 구현체를 주입해서 LLM, 네트워크 없이 테스트)

backend 폴더에서 실행:
    python -m unittest discover -s tests/crag -t .
"""
import unittest

from app.crag.config import CRAGConfig
from app.crag.models import Action, Document, Source
from app.crag.pipeline import CRAGPipeline

from tests.trace import TraceTestCase


# ======================================================================
# 테스트용 구현체들 (interfaces의 Protocol 모양만 맞추면 됨)
# ======================================================================
class FakeRetriever:
    def __init__(self, docs):
        self.docs = docs
        self.queries = []

    def retrieve(self, query):
        self.queries.append(query)
        return list(self.docs)


class FakeEvaluator:
    """근거 내용 → 점수 표를 받아서 그대로 점수를 붙여줌"""

    def __init__(self, scores):
        self.scores = scores

    def evaluate(self, question, docs):
        return [d.with_score(self.scores.get(d.content, 0.0)) for d in docs]


class FakeLLM:
    def chat(self, prompt, system=""):
        return "서버프로그래밍 과목을 추천합니다 [1]"

    def chat_json(self, prompt):
        return {"query": "백엔드 개발자 추천 교과목 NCS"}


def graph_doc(text):
    return Document(source=Source.GRAPH, content=text)


WEB_DOC = Document(source=Source.WEB, content="웹 결과: 백엔드 개발자 추천 과목", url="https://example.com")
QUESTION = "백엔드 개발자가 되려면 어떤 과목을 들어야 해?"
RELATED = "(Job) 백엔드 개발자 -[REQUIRES]-> (CompetencyUnit) 서버프로그램 구현"
NOISE = "(Job) 모바일 앱 개발자 -[REQUIRES]-> (CompetencyUnit) 인터페이스 구현"


def make_pipeline(graph_docs, scores):
    graph = FakeRetriever(graph_docs)
    web = FakeRetriever([WEB_DOC])
    pipeline = CRAGPipeline(graph, web, FakeEvaluator(scores), FakeLLM(), CRAGConfig())
    return pipeline, graph, web


# ======================================================================
# 테스트
# ======================================================================
class CRAGPipelineTest(TraceTestCase):
    def show_case(self, graph_docs, scores):
        self.show("질문", QUESTION)
        self.show("설정", {"upper": CRAGConfig().upper, "lower": CRAGConfig().lower})
        self.show("그래프 검색 결과 (샘플)", [d.content for d in graph_docs])
        self.show("근거 평가 점수 (샘플, 근거 → 점수)", scores)
        self.show("웹 검색 결과 (샘플)", [WEB_DOC.content])

    def test_correct_uses_graph_only(self):
        """최고점 0.9 ≥ upper → CORRECT, 0.3 미만 근거는 버리고 웹 검색 안 함"""
        docs, scores = [graph_doc(RELATED), graph_doc(NOISE)], {RELATED: 0.9, NOISE: 0.1}
        self.show_case(docs, scores)
        pipeline, _, web = make_pipeline(docs, scores)
        result = pipeline.run(QUESTION)
        self.result("판정, 최종 근거, 웹 검색 호출", {
            "action": result.action, "documents": [d.content for d in result.documents],
            "web_queries": web.queries,
        })
        self.assertEqual(result.action, Action.CORRECT)
        self.assertEqual([d.content for d in result.documents], [RELATED])  # 0.3 미만인 NOISE는 버려짐
        self.assertEqual(web.queries, [])  # 웹 검색 안 함

    def test_ambiguous_uses_graph_and_web(self):
        """최고점 0.5 (lower~upper 사이) → AMBIGUOUS, 그래프 + 웹 근거 같이 사용"""
        docs, scores = [graph_doc(RELATED)], {RELATED: 0.5}
        self.show_case(docs, scores)
        pipeline, _, web = make_pipeline(docs, scores)
        result = pipeline.run(QUESTION)
        self.result("판정, 최종 근거 출처, 웹 검색어", {
            "action": result.action, "sources": [d.source for d in result.documents],
            "web_queries": web.queries,
        })
        self.assertEqual(result.action, Action.AMBIGUOUS)
        self.assertEqual([d.source for d in result.documents], [Source.GRAPH, Source.WEB])
        self.assertEqual(web.queries, ["백엔드 개발자 추천 교과목 NCS"])

    def test_incorrect_uses_web_only(self):
        """최고점 0.1 < lower → INCORRECT, 그래프 근거 버리고 웹 근거만 사용"""
        docs, scores = [graph_doc(NOISE)], {NOISE: 0.1}
        self.show_case(docs, scores)
        pipeline, _, _ = make_pipeline(docs, scores)
        result = pipeline.run(QUESTION)
        self.result("판정, 최종 근거 출처", {
            "action": result.action, "sources": [d.source for d in result.documents],
        })
        self.assertEqual(result.action, Action.INCORRECT)
        self.assertEqual([d.source for d in result.documents], [Source.WEB])

    def test_no_graph_result_is_incorrect(self):
        """그래프 검색 결과가 0개면 평가 없이 바로 INCORRECT"""
        self.show_case([], {})
        pipeline, _, _ = make_pipeline([], {})
        result = pipeline.run(QUESTION)
        self.result("판정", result.action)
        self.assertEqual(result.action, Action.INCORRECT)

    def test_evaluator_does_not_change_original(self):
        """점수를 붙여도 원본 근거(Document)는 바뀌지 않음 (frozen dataclass)"""
        original = graph_doc(RELATED)
        self.show("원본 근거", original)
        scored = FakeEvaluator({RELATED: 0.9}).evaluate(QUESTION, [original])
        self.result("원본 / 점수 붙은 새 객체", {"original": original, "scored": scored[0]})
        self.assertIsNone(original.score)

    def test_invalid_config(self):
        """upper가 lower보다 작으면 설정을 만들 때 바로 ValueError"""
        self.show("잘못된 설정", {"upper": 0.3, "lower": 0.7})
        with self.assertRaises(ValueError) as ctx:
            CRAGConfig(upper=0.3, lower=0.7)
        self.result("발생한 오류", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
