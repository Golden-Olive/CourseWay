"""직업 → 필요한 직무 목록 테스트 (MySQL 없이)
- NCS 매핑 파일 목록 만들기, 확인용 파일
- 배치가 [A] 직무 찾기 직후 job_duties에 저장 (직무 분석이 실패해도 목록은 남음)
- API(GET /roadmap/duties): job_duties를 로드맵 저장소로 읽음

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_job_duty_list -v
"""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.batch.job_builder import JobRoadmapBuilder
from app.batch.job_duty_list import write_files
from app.domain.models import Duty, Job
from app.repositories.ncs_files import load_job_duties

MAP_CSV = """세분류코드,세분류명,직책번호,직책수준,원래직책명,직업코드,정제직책명,처리
D1,응용SW엔지니어링,P1,5,응용SW 개발자,J1,SW 개발자,그대로
D1,응용SW엔지니어링,P2,6,응용SW 책임자,J1,SW 개발자,그대로
D2,DB엔지니어링,P3,4,DB 개발자,J1,SW 개발자,그대로
D3,없는직무,P4,3,없는 직무 직책,J1,SW 개발자,그대로
D2,DB엔지니어링,P5,5,DB 관리자,J9,DB에 없는 직업,그대로
"""


def _map_file(folder: Path) -> Path:
    path = folder / "map.csv"
    path.write_text(MAP_CSV, encoding="utf-8-sig")
    return path


class FakeRepo:
    """로드맵 저장소 흉내 (job_duties만)"""
    def __init__(self):
        self.jobs = [Job("J1", "SW 개발자"), Job("J2", "분석 전 직업")]
        self.job_duties: dict[str, list[Duty]] = {}
        self.links_saved: list[str] = []

    def find_job(self, name): return next((j for j in self.jobs if j.name == name), None)
    def list_job_duties(self, job_id): return list(self.job_duties.get(job_id, []))
    def save_job_duties(self, job_id, duties): self.job_duties[job_id] = list(duties)
    def is_job_processed(self, job_id): return False
    def is_duty_processed(self, duty_id): return False
    def save_duty_links(self, duty_id, links): self.links_saved.append(duty_id)


class FakeFinder:
    def find_duties(self, job): return [Duty("D1", "응용SW엔지니어링", 80.0), Duty("D2", "DB엔지니어링", 40.0)]


class FailingLinker:
    def link_with_evidence(self, duty):
        if duty.id == "D2":
            raise RuntimeError("LLM 오류")
        return [], None


class JobDutyListTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.job_duties = load_job_duties(_map_file(self.folder))

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_groups_and_orders(self):
        rows = self.job_duties["J1"]
        self.assertEqual([r.duty_code for r in rows], ["D1", "D2", "D3"])     # 직책 수가 많은 직무가 먼저
        self.assertEqual(rows[0].title_count, 2)
        self.assertEqual(rows[0].levels, (5, 6))

    def test_files_for_review(self):
        csv_path, json_path = write_files(self.job_duties, {"J1": "SW 개발자"}, self.folder / "out")
        lines = csv_path.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(lines[0], "직업코드,직업명,순서,세분류코드,세분류명,직책수,직책수준")
        self.assertIn("J1,SW 개발자,1,D1,응용SW엔지니어링,2,\"5,6\"", lines)
        self.assertIn('"name": "SW 개발자"', json_path.read_text(encoding="utf-8"))


class SaveAtFindTest(unittest.TestCase):
    def test_duties_saved_right_after_finding_even_if_a_duty_fails(self):
        repo = FakeRepo()
        report = JobRoadmapBuilder(repo, FakeFinder(), FailingLinker()).ensure(repo.jobs[0])
        self.assertEqual(report.failed, ["DB엔지니어링"])                      # 직무 분석은 일부 실패
        self.assertEqual([d.id for d in repo.list_job_duties("J1")], ["D1", "D2"])   # 직무 목록은 이미 저장됨


class JobDutiesApiTest(unittest.TestCase):
    def setUp(self):
        from app.main import app
        from app.server.api.deps import get_repository
        repo = FakeRepo()
        repo.save_job_duties("J1", FakeFinder().find_duties(repo.jobs[0]))
        self.app, self.dep = app, get_repository
        app.dependency_overrides[get_repository] = lambda: repo
        self.client = TestClient(app)

    def tearDown(self):
        self.app.dependency_overrides.pop(self.dep, None)

    def test_duties_of_job(self):
        r = self.client.get("/roadmap/duties", params={"job": "SW 개발자"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"job": "SW 개발자", "duties": [
            {"code": "D1", "name": "응용SW엔지니어링", "relevance": 80.0},
            {"code": "D2", "name": "DB엔지니어링", "relevance": 40.0}]})

    def test_job_without_saved_duties_is_empty(self):
        r = self.client.get("/roadmap/duties", params={"job": "분석 전 직업"})
        self.assertEqual((r.status_code, r.json()["duties"]), (200, []))

    def test_unknown_job_is_404(self):
        self.assertEqual(self.client.get("/roadmap/duties", params={"job": "없는 직업"}).status_code, 404)

    def test_job_is_required(self):
        self.assertEqual(self.client.get("/roadmap/duties").status_code, 422)


if __name__ == "__main__":
    unittest.main()
