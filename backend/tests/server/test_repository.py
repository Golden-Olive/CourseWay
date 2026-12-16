"""저장소 테스트: 분석 결과 저장, 파일에 기록 후 다시 읽기

backend 폴더에서 실행:
    python -m unittest discover -s tests/server -t .
"""
import tempfile
import unittest
from pathlib import Path

from app.server.domain.models import CourseJobLink
from app.server.repositories.roadmap_repository import SampleRoadmapRepository

from tests.trace import TraceTestCase


class SampleRoadmapRepositoryTest(TraceTestCase):
    def test_starts_from_sample(self):
        """처음에는 샘플 데이터에서 시작 (백엔드 개발자만 분석된 상태)"""
        repo = SampleRoadmapRepository(store_path=None)
        backend, mobile = repo.find_job("백엔드 개발자"), repo.find_job("모바일 앱 개발자")
        self.result("분석 여부", {"백엔드": repo.is_job_processed(backend.id), "모바일": repo.is_job_processed(mobile.id)})
        self.assertTrue(repo.is_job_processed(backend.id))
        self.assertFalse(repo.is_job_processed(mobile.id))

    def test_save_replaces_course_links_and_persists(self):
        """과목 연결 저장 → 그 과목의 예전 연결은 교체, 파일에 기록되고 다시 읽어도 유지"""
        with tempfile.TemporaryDirectory() as d:
            store = Path(d) / "store.json"
            repo = SampleRoadmapRepository(store_path=store)
            course = next(c for c in repo.list_courses() if c.name == "서버프로그래밍")
            self.show("저장 전 서버프로그래밍 연결", repo.list_links(course_ids=[course.id]))
            new = [CourseJobLink(course.id, "job_frontend", None, 0.5, "web", "candidate")]
            repo.save_course_links(course.id, new)
            repo.mark_job_processed("job_frontend")

            reloaded = SampleRoadmapRepository(store_path=store)
            links = reloaded.list_links(course_ids=[course.id])
            self.result("다시 읽은 서버프로그래밍 연결", links)
            self.assertEqual(links, new)
            self.assertTrue(reloaded.is_job_processed("job_frontend"))


if __name__ == "__main__":
    unittest.main()
