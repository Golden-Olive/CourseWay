"""CRAG API 테스트 (테스트용 구현체를 넣은 파이프라인 사용, LLM·네트워크 없이)

backend 폴더에서 실행:
    python -m unittest discover -s tests/server -t .
"""
import unittest

from fastapi.testclient import TestClient

from app.crag.config import CRAGConfig
from app.crag.models import Document, Source
from app.crag.pipeline import CRAGPipeline
from app.main import app
from app.server.api.deps import get_crag_pipeline

from tests.trace import TraceTestCase

QUESTION = "백엔드 개발자"
RELATED = "(Job) 백엔드 개발자 -[REQUIRES]-> (CompetencyUnit) 서버프로그램 구현"
NOISE = "(Job) 모바일 앱 개발자 -[REQUIRES]-> (CompetencyUnit) 인터페이스 구현"
SCORES = {RELATED: 0.9, NOISE: 0.2}


# ======================================================================
# 테스트용 구현체들
# ======================================================================
class SampleRetriever:
    def __init__(self, docs):
        self.docs = docs

    def retrieve(self, query):
        return list(self.docs)


class SampleEvaluator:
    def evaluate(self, question, docs):
        return [d.with_score(SCORES.get(d.content, 0.0)) for d in docs]


class SampleLLM:
    def chat(self, prompt, system=""):
        return "백엔드 개발자는 서버프로그램 구현 역량이 필요합니다. [1]"

    def chat_json(self, prompt):
        return {"query": "백엔드 개발자 교과목"}


def sample_pipeline() -> CRAGPipeline:
    graph_docs = [Document(source=Source.GRAPH, content=c) for c in (RELATED, NOISE)]
    return CRAGPipeline(
        SampleRetriever(graph_docs), SampleRetriever([]), SampleEvaluator(), SampleLLM(), CRAGConfig()
    )


class CragApiTest(TraceTestCase):
    def setUp(self):
        super().setUp()
        app.dependency_overrides[get_crag_pipeline] = sample_pipeline
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        super().tearDown()

    def test_run_crag_returns_action_and_answer(self):
        """GET /crag: 판정, 사용한 근거(0.3 미만 제외), 답변을 반환"""
        self.show("요청", {"GET": "/crag", "params": {"question": QUESTION}})
        self.show("근거 평가 점수 (샘플)", SCORES)
        res = self.client.get("/crag", params={"question": QUESTION})
        body = res.json()
        self.result("응답", {"status": res.status_code, "action": body["action"],
                             "documents": [d["content"] for d in body["documents"]],
                             "answer": body["answer"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(body["action"], "CORRECT")
        self.assertEqual([d["content"] for d in body["documents"]], [RELATED])

    def test_question_required_422(self):
        """GET /crag: question이 없으면 422"""
        res = self.client.get("/crag")
        self.result("응답 코드", res.status_code)
        self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
