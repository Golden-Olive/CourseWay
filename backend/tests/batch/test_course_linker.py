"""[B] 과목 분석기 테스트: 과목 질문으로 CRAG 근거를 모으고 레코드로 바꾸는지 확인

backend 폴더에서 실행:
    python -m unittest discover -s tests/batch -t .
"""
import unittest

from app.batch.course_linker import CourseLinker

from tests.trace import TraceTestCase
from .fakes import COURSE, GRAPH_DOC, FakeCollector, make_extractor


class RecordingCollector(FakeCollector):
    def __init__(self, docs):
        super().__init__(docs)
        self.questions = []

    def collect_evidence(self, question):
        self.questions.append(question)
        return super().collect_evidence(question)


class CourseLinkerTest(TraceTestCase):
    def test_link_builds_question_and_records(self):
        """과목 이름으로 질문을 만들어 근거를 모으고, 연결 레코드로 바꿈"""
        collector = RecordingCollector([GRAPH_DOC])
        extractor = make_extractor({"links": [
            {"job": "백엔드 개발자", "ncs_unit": "서버프로그램 구현", "relevance": 0.9, "evidence": [1]},
        ]})
        self.show("과목", COURSE.name)
        links = CourseLinker(collector, extractor).link(COURSE)
        self.result("CRAG에 보낸 질문 / 연결 레코드", {"questions": collector.questions, "links": links})
        self.assertEqual(collector.questions, ["서버프로그래밍 과목과 관련된 직무와 NCS 능력단위는?"])
        self.assertEqual([l.job_id for l in links], ["job_backend"])


if __name__ == "__main__":
    unittest.main()
