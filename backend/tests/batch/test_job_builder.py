"""직무 분석 흐름 테스트: DB에 있으면 재사용, 없으면 분석 후 저장

backend 폴더에서 실행:
    python -m unittest discover -s tests/batch -t .
"""
import unittest

from app.batch.job_builder import JobRoadmapBuilder

from tests.trace import TraceTestCase
from .fakes import FakeFinder, FakeLinker, memory_repo


class JobRoadmapBuilderTest(TraceTestCase):
    def setUp(self):
        super().setUp()
        self.repo = memory_repo()

    def test_processed_job_is_cached(self):
        """이미 분석된 직무(백엔드 개발자)는 과목 찾기·분석 없이 바로 끝남"""
        finder, linker = FakeFinder(self.repo, []), FakeLinker()
        report = JobRoadmapBuilder(self.repo, finder, linker).ensure(self.repo.find_job("백엔드 개발자"))
        self.result("결과", report)
        self.assertTrue(report.cached)
        self.assertEqual((finder.called, linker.called), (0, []))

    def test_new_job_reuses_processed_course_and_saves(self):
        """새 직무: 분석된 과목(서버프로그래밍)은 재사용, 처음 보는 과목만 분석 후 저장"""
        job = self.repo.find_job("모바일 앱 개발자")
        finder = FakeFinder(self.repo, ["서버프로그래밍", "모바일프로그래밍"])
        linker = FakeLinker()
        self.show("과목 후보 (샘플)", finder.names)
        report = JobRoadmapBuilder(self.repo, finder, linker).ensure(job)
        self.result("결과", report)
        self.assertEqual(report.reused, ["서버프로그래밍"])
        self.assertEqual(report.processed, ["모바일프로그래밍"])
        self.assertTrue(self.repo.is_job_processed(job.id))
        mobile_course = next(c for c in self.repo.list_courses() if c.name == "모바일프로그래밍")
        self.assertTrue(self.repo.is_course_processed(mobile_course.id))

    def test_failure_keeps_job_unprocessed(self):
        """과목 하나가 실패하면 직무를 '분석 끝남'으로 표시하지 않음 (다음에 다시 시도)"""
        job = self.repo.find_job("모바일 앱 개발자")
        finder = FakeFinder(self.repo, ["모바일프로그래밍", "모바일플랫폼"])
        report = JobRoadmapBuilder(self.repo, finder, FakeLinker(fail_on="모바일플랫폼")).ensure(job)
        self.result("결과", report)
        self.assertEqual(report.failed, ["모바일플랫폼"])
        self.assertFalse(self.repo.is_job_processed(job.id))

    def test_second_run_is_cached(self):
        """한 번 분석이 끝난 직무는 다음 실행 때 바로 끝남"""
        job = self.repo.find_job("모바일 앱 개발자")
        builder = JobRoadmapBuilder(self.repo, FakeFinder(self.repo, ["모바일프로그래밍"]), FakeLinker())
        builder.ensure(job)
        report = builder.ensure(job)
        self.result("두 번째 결과", report)
        self.assertTrue(report.cached)


if __name__ == "__main__":
    unittest.main()
