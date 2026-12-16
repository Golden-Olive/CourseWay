"""[A] 과목 후보 찾기 테스트: 그래프 → (없으면) LLM 순서로 찾는지 확인

backend 폴더에서 실행:
    python -m unittest discover -s tests/batch -t .
"""
import unittest

from app.batch.course_finder import FallbackCourseFinder, GraphCourseFinder, LLMCourseFinder

from tests.trace import TraceTestCase
from .fakes import FakeLLM, memory_repo


class CourseFinderTest(TraceTestCase):
    def setUp(self):
        super().setUp()
        self.repo = memory_repo()
        self.mobile = self.repo.find_job("모바일 앱 개발자")
        self.frontend = self.repo.find_job("웹 프론트엔드 개발자")

    def test_graph_finds_courses_by_path(self):
        """그래프 경로(모바일 앱 개발자 → 능력단위 ← 과목)로 과목을 찾음"""
        self.show("직무", self.mobile.name)
        courses = GraphCourseFinder(self.repo).find_courses(self.mobile)
        self.result("찾은 과목", [c.name for c in courses])
        self.assertEqual([c.name for c in courses], ["모바일프로그래밍"])

    def test_llm_drops_unknown_course(self):
        """LLM이 고른 과목 중 교육과정에 없는 과목은 버림"""
        llm = FakeLLM({"courses": ["프론트엔드기술", "없는과목"]})
        self.show("LLM 응답 (샘플)", llm.response)
        courses = LLMCourseFinder(llm, self.repo).find_courses(self.frontend)
        self.result("찾은 과목", [c.name for c in courses])
        self.assertEqual([c.name for c in courses], ["프론트엔드기술"])

    def test_fallback_uses_llm_when_graph_empty(self):
        """그래프에 없는 직무(웹 프론트엔드 개발자)는 LLM으로 넘어감"""
        llm = FakeLLM({"courses": ["웹디자인"]})
        finder = FallbackCourseFinder(GraphCourseFinder(self.repo), LLMCourseFinder(llm, self.repo))
        courses = finder.find_courses(self.frontend)
        self.result("찾은 과목", [c.name for c in courses])
        self.assertEqual([c.name for c in courses], ["웹디자인"])


if __name__ == "__main__":
    unittest.main()
