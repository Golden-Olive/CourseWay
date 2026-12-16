"""LLMLinkExtractor 테스트: LLM 응답을 검증해서 연결 레코드로 바꾸는지 확인

backend 폴더에서 실행:
    python -m unittest discover -s tests/batch -t .
"""
import unittest

from tests.trace import TraceTestCase
from .fakes import COURSE, GRAPH_DOC, JOBS, UNITS, WEB_DOC, make_extractor


class LinkExtractorTest(TraceTestCase):
    def run_case(self, docs, llm_response):
        self.show("과목", COURSE)
        self.show("직무 목록 / 직무별 능력단위", {"jobs": [j.name for j in JOBS], "units": UNITS})
        self.show("CRAG 근거", [f"({d.source.value}) {d.content}" for d in docs])
        self.show("LLM 응답 (샘플)", llm_response)
        links = make_extractor(llm_response).extract(COURSE, docs)
        self.result("연결 레코드", links)
        return links

    def test_graph_evidence_is_verified(self):
        """그래프 근거만 사용한 연결 → source=graph, status=verified"""
        [link] = self.run_case([GRAPH_DOC], {"links": [
            {"job": "백엔드 개발자", "ncs_unit": "서버프로그램 구현", "relevance": 0.9, "evidence": [1]},
        ]})
        self.assertEqual((link.job_id, link.source, link.status), ("job_backend", "graph", "verified"))
        self.assertEqual(link.ncs_unit, "서버프로그램 구현")

    def test_web_evidence_is_candidate(self):
        """웹 근거가 하나라도 섞이면 → source=web, status=candidate"""
        [link] = self.run_case([GRAPH_DOC, WEB_DOC], {"links": [
            {"job": "백엔드 개발자", "ncs_unit": None, "relevance": 0.8, "evidence": [1, 2]},
        ]})
        self.assertEqual((link.source, link.status), ("web", "candidate"))

    def test_unknown_job_is_dropped(self):
        """직무 목록에 없는 직무(LLM이 지어낸 직무)는 버림"""
        links = self.run_case([GRAPH_DOC], {"links": [
            {"job": "우주비행사", "relevance": 0.9, "evidence": [1]},
        ]})
        self.assertEqual(links, [])

    def test_no_evidence_is_dropped(self):
        """근거 번호가 없는 연결은 버림 (근거 없는 연결 금지)"""
        links = self.run_case([GRAPH_DOC], {"links": [
            {"job": "백엔드 개발자", "relevance": 0.9, "evidence": []},
        ]})
        self.assertEqual(links, [])

    def test_low_relevance_is_dropped(self):
        """관련도가 기준(0.3)보다 낮으면 버림"""
        links = self.run_case([GRAPH_DOC], {"links": [
            {"job": "백엔드 개발자", "relevance": 0.1, "evidence": [1]},
        ]})
        self.assertEqual(links, [])

    def test_unit_outside_job_list_becomes_none(self):
        """그 직무의 능력단위 목록에 없는 능력단위는 null로 바꿈"""
        [link] = self.run_case([GRAPH_DOC], {"links": [
            {"job": "백엔드 개발자", "ncs_unit": "모바일 UI 구현", "relevance": 0.9, "evidence": [1]},
        ]})
        self.assertIsNone(link.ncs_unit)

    def test_no_docs_no_llm_call(self):
        """근거가 0개면 LLM을 호출하지 않고 연결 0개"""
        links = self.run_case([], None)   # 호출되면 오류가 나도록 None
        self.assertEqual(links, [])


if __name__ == "__main__":
    unittest.main()
