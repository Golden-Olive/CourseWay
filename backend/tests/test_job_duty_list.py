"""직업 → 필요한 직무 목록 테스트 (MySQL 없이, 메모리 SQLite와 임시 CSV로)
- 목록 만들기, DB 저장·읽기, 확인용 파일, API(GET /roadmap/duties)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_job_duty_list -v
"""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app.batch.job_duty_list import write_files
from app.repositories.job_required_duty_repository import TABLE, JobRequiredDutyRepository, RequiredDuty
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


def _engine():
    engine = create_engine("sqlite://", poolclass=StaticPool,           # 메모리 DB를 여러 스레드(API)에서 같이 씀
                           connect_args={"check_same_thread": False})
    with engine.begin() as c:
        c.execute(text("CREATE TABLE jobs (id INTEGER PRIMARY KEY, code TEXT, name TEXT)"))
        c.execute(text("CREATE TABLE ncs_duties (id INTEGER PRIMARY KEY, code TEXT, name TEXT)"))
        c.execute(text(f"CREATE TABLE {TABLE} (job_id INT, duty_id INT, title_count INT, sort_order INT, "
                       "PRIMARY KEY (job_id, duty_id))"))
        c.execute(text("INSERT INTO jobs VALUES (1, 'J1', 'SW 개발자'), (2, 'J2', '저장 전 직업')"))
        c.execute(text("INSERT INTO ncs_duties VALUES (10, 'D1', '응용SW엔지니어링'), (20, 'D2', 'DB엔지니어링')"))
    return engine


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

    def test_save_skips_missing_and_is_repeatable(self):
        engine = _engine()
        repo = JobRequiredDutyRepository(engine)
        report = repo.save_all(self.job_duties)
        self.assertEqual(report.missing_jobs, ["J9"])
        self.assertEqual(report.missing_duties, [("J1", "D3")])
        repo.save_all(self.job_duties)                                        # 두 번 저장해도 같은 결과
        with engine.connect() as c:
            rows = c.execute(text(f"SELECT duty_id, title_count, sort_order FROM {TABLE} ORDER BY sort_order")).all()
        self.assertEqual([tuple(r) for r in rows], [(10, 2, 0), (20, 1, 1)])

    def test_read_after_save(self):
        repo = JobRequiredDutyRepository(_engine())
        repo.save_all(self.job_duties)
        self.assertEqual(repo.list_for_job("J1"),
                         [RequiredDuty("D1", "응용SW엔지니어링", 2), RequiredDuty("D2", "DB엔지니어링", 1)])
        self.assertEqual(repo.list_for_job("없는직업"), [])

    def test_read_without_table_returns_empty(self):
        engine = create_engine("sqlite://")                                   # 표가 아직 없는 DB
        self.assertEqual(JobRequiredDutyRepository(engine).list_for_job("J1"), [])

    def test_files_for_review(self):
        csv_path, json_path = write_files(self.job_duties, {"J1": "SW 개발자"}, self.folder / "out")
        lines = csv_path.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(lines[0], "직업코드,직업명,순서,세분류코드,세분류명,직책수,직책수준")
        self.assertIn("J1,SW 개발자,1,D1,응용SW엔지니어링,2,\"5,6\"", lines)
        self.assertIn('"name": "SW 개발자"', json_path.read_text(encoding="utf-8"))


class JobDutiesApiTest(unittest.TestCase):
    def setUp(self):
        from app.main import app
        from app.server.api.deps import get_job_required_duty_repository
        self.tmp = tempfile.TemporaryDirectory()
        repo = JobRequiredDutyRepository(_engine())
        repo.save_all(load_job_duties(_map_file(Path(self.tmp.name))))
        self.app, self.dep = app, get_job_required_duty_repository
        app.dependency_overrides[get_job_required_duty_repository] = lambda: repo
        self.client = TestClient(app)

    def tearDown(self):
        self.app.dependency_overrides.pop(self.dep, None)
        self.tmp.cleanup()

    def test_duties_of_job(self):
        r = self.client.get("/roadmap/duties", params={"job": "SW 개발자"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"job": "SW 개발자", "duties": [
            {"code": "D1", "name": "응용SW엔지니어링", "title_count": 2},
            {"code": "D2", "name": "DB엔지니어링", "title_count": 1}]})

    def test_job_without_saved_duties_is_empty(self):
        r = self.client.get("/roadmap/duties", params={"job": "저장 전 직업"})
        self.assertEqual((r.status_code, r.json()["duties"]), (200, []))

    def test_unknown_job_is_404(self):
        self.assertEqual(self.client.get("/roadmap/duties", params={"job": "없는 직업"}).status_code, 404)

    def test_job_is_required(self):
        self.assertEqual(self.client.get("/roadmap/duties").status_code, 422)


if __name__ == "__main__":
    unittest.main()
