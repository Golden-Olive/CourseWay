"""상상로드 API 테스트 (OpenAI·DB 없이, 실제 서비스 + 작은 가짜 트랙 표·그래프·JSON 저장소)
- /sangsang/tracks, /job/sets, /job/status, /track/jobs, /roadmap
- 분석 안 된 직업 → 202, 잘못된 세트 → 400, 없는 직업 → 404, 저장된 로드맵 재사용
- 로드맵 과목마다 설명(description)과 연결된 직무(duties)
- 기존 GET /roadmap: 1위 세트 로드맵이 없으면 요청 때 만들기 (_ensure_top_roadmap)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_sangsang_api -v
"""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.batch.combo_explainer import ComboExplainer
from app.batch.combo_roadmap import ComboRoadmapBuilder
from app.batch.job_builder import BuildReport
from app.batch.job_explainer import TrackJobExplainer
from app.batch.track_combos import TrackComboFinder
from app.batch.track_job_flow import TrackJobRecommender
from app.repositories.track_combo_store import JsonTrackComboStore
from app.roadmap.service import SangsangRoadService
from app.server.services.build_service import RoadmapBuildService

from .test_track_combos import COURSE_DUTIES, JOB, FakeRepo, catalog
from .test_track_jobs import catalog_with_department, finder


class Repo(FakeRepo):
    processed = True

    def find_job(self, name): return JOB if name == JOB.name else None
    def is_job_processed(self, job_id): return self.processed
    def get_duties(self, duty_ids): return [d for d in self.duties if d.id in duty_ids]
    def track_groups(self): return {"T1": "컴퓨터공학부", "T2": "컴퓨터공학부", "D": "창의융합대학"}   # T3는 일부러 없음


class Catalog:
    """과목 설명 흉내 (courses.json 대신)"""
    def description(self, code): return f"{code} 설명"


class Jobs:
    """직업 분석 흉내 (실제 분석 대신 바로 끝남)"""
    def __init__(self):
        self.calls = 0

    def ensure(self, job):
        self.calls += 1
        return BuildReport(job=job.name, cached=True)


class SangsangApiTest(unittest.TestCase):
    def setUp(self):
        from app.main import app
        from app.server.api.deps import (get_build_service, get_course_catalog_or_none, get_repository,
                                         get_sangsang_service)
        self.tmp = tempfile.TemporaryDirectory()
        store = JsonTrackComboStore(Path(self.tmp.name))
        combos = TrackComboFinder(catalog()).find({"C1": 0.5, "C2": 0.4, "C3": 0.2, "C4": 0.1}, COURSE_DUTIES, [])
        ComboExplainer(None).explain(JOB.name, [], combos)
        store.save_combos(JOB.id, combos)
        self.repo, self.jobs = Repo(), Jobs()
        cat = catalog_with_department()
        self.service = SangsangRoadService(
            self.repo, cat, self.jobs, ComboRoadmapBuilder(self.repo, cat, store),
            TrackJobRecommender(cat, finder({"J1", "J2"}), TrackJobExplainer(None), store), store)
        self.builds = RoadmapBuildService(self.repo, builder_factory=lambda: self.jobs)
        self.app = app
        app.dependency_overrides[get_repository] = lambda: self.repo
        app.dependency_overrides[get_sangsang_service] = lambda: self.service
        app.dependency_overrides[get_build_service] = lambda: self.builds
        app.dependency_overrides[get_course_catalog_or_none] = lambda: Catalog()
        self.client = TestClient(app)

    def tearDown(self):
        self.app.dependency_overrides.clear()
        self.tmp.cleanup()

    def test_tracks(self):
        r = self.client.get("/sangsang/tracks").json()
        self.assertEqual([t["name"] for t in r["tracks"]], ["모바일트랙", "빅데이터트랙", "웹공학트랙"])   # 이름순, 교양 제외
        self.assertEqual(r["departments"], [{"code": "D", "name": "AI응용학과", "group": "창의융합대학"}])
        self.assertEqual({t["code"]: t["group"] for t in r["tracks"]},
                         {"T1": "컴퓨터공학부", "T2": "컴퓨터공학부", "T3": "미분류"})   # DB에 없는 코드는 빼지 않고 미분류

    def test_other_track_refs_unchanged(self):
        body = self.client.get("/sangsang/job/sets", params={"job": JOB.name}).json()
        self.assertEqual(set(body["sets"][0]["tracks"][0]), {"code", "name"})   # /tracks 말고는 group 없음

    def test_job_sets(self):
        r = self.client.get("/sangsang/job/sets", params={"job": JOB.name})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual([d["name"] for d in body["duties"]], ["응용SW엔지니어링", "DB엔지니어링"])
        self.assertEqual([(s["set"], s["rank"]) for s in body["sets"]], [("T1,T2", 1), ("T1,T3", 2), ("T2,T3", 3)])
        first = body["sets"][0]
        self.assertEqual((first["score"], first["kind"], first["roadmap_saved"]), (1.0, "트랙", False))
        self.assertTrue(65 <= len(first["reason"]) <= 80)
        self.assertEqual(first["tracks"], [{"code": "T1", "name": "웹공학트랙"}, {"code": "T2", "name": "모바일트랙"}])
        self.assertTrue(first["evidence"])

    def test_roadmap_built_then_saved(self):
        r = self.client.get("/sangsang/roadmap", params={"job": JOB.name, "set": "T2,T1"})   # 순서 상관없음
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual((body["set"], body["cached"], body["stored"], len(body["semesters"])), ("T1,T2", False, True, 8))
        self.assertEqual(body["total_credits"], sum(s["credits"] for s in body["semesters"]))
        again = self.client.get("/sangsang/roadmap", params={"job": JOB.name, "set": "T1+T2"}).json()   # +로 보내도 됨
        self.assertTrue(again["cached"])
        sets = self.client.get("/sangsang/job/sets", params={"job": JOB.name}).json()["sets"]
        self.assertTrue(sets[0]["roadmap_saved"])

    def test_roadmap_course_description_and_duties(self):
        body = self.client.get("/sangsang/roadmap", params={"job": JOB.name, "set": "T1,T2"}).json()
        courses = {c["code"]: c for s in body["semesters"] for c in s["courses"]}
        self.assertEqual(courses["C1"]["description"], "C1 설명")
        self.assertEqual(courses["C1"]["duties"], [{"code": "D1", "name": "응용SW엔지니어링", "selected": True,
                                                    "relevance": 0.5, "ncs_units": []}])
        linked = {"C1", "C2", "C3", "C4"}
        self.assertTrue(all(c["duties"] == [] for code, c in courses.items() if code not in linked))

    def test_track_jobs(self):
        r = self.client.get("/sangsang/track/jobs", params={"set": "T2,T1"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual((body["set"], [j["code"] for j in body["jobs"]]), ("T1,T2", ["J1", "J2"]))
        self.assertEqual(body["jobs"][0]["score"], 1.0)
        self.assertTrue(all(65 <= len(j["reason"]) <= 80 for j in body["jobs"]))

    def test_errors(self):
        self.assertEqual(self.client.get("/sangsang/track/jobs", params={"set": "T1"}).status_code, 400)          # 트랙 1개
        self.assertEqual(self.client.get("/sangsang/track/jobs", params={"set": "T1,D"}).status_code, 400)        # 트랙 + 학과
        self.assertEqual(self.client.get("/sangsang/roadmap", params={"job": JOB.name, "set": "T1"}).status_code, 400)
        self.assertEqual(self.client.get("/sangsang/roadmap", params={"job": "없는 직업", "set": "T1,T2"}).status_code, 404)
        self.assertEqual(self.client.get("/sangsang/job/sets", params={"job": "없는 직업"}).status_code, 404)
        self.assertEqual(self.client.get("/sangsang/job/sets").status_code, 422)

    def test_not_analyzed_job_starts_analysis(self):
        self.repo.processed = False
        r = self.client.get("/sangsang/job/sets", params={"job": JOB.name})
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.json()["job"], JOB.name)
        self.assertEqual(self.jobs.calls, 1)                                      # 뒤에서 분석 (서비스 analyze 흉내)
        r = self.client.get("/sangsang/roadmap", params={"job": JOB.name, "set": "T1,T2"})
        self.assertEqual(r.status_code, 202)                                      # 로드맵도 분석 끝날 때까지 202
        status = self.client.get("/sangsang/job/status", params={"job": JOB.name}).json()
        self.assertIn(status["status"], {"not_started", "processing", "ready", "failed"})

    def test_analysis_without_result_is_failed(self):
        """분석이 오류 없이 끝났는데 결과가 없으면(직무 0개 등) failed → 화면이 기다리기를 멈춤"""
        from app.server.services.build_service import NO_RESULT
        self.repo.processed = False
        self.builds.run(JOB)                                                      # 흉내 분석: 끝나지만 저장된 것 없음
        status = self.client.get("/sangsang/job/status", params={"job": JOB.name}).json()
        self.assertEqual((status["status"], status["detail"]), ("failed", NO_RESULT))


class EnsureTopRoadmapTest(unittest.TestCase):
    """기존 GET /roadmap: 1위 세트 로드맵이 없을 때만 서비스로 만듦"""
    def test_only_when_missing(self):
        from app.server.api.routers.roadmap import _ensure_top_roadmap

        class Svc:
            calls = 0
            def make_top_roadmap(self, job): Svc.calls += 1

        class HasRepo:
            def __init__(self, has): self.has = has
            def has_job_roadmap(self, job_id, job_rank=1): return self.has

        _ensure_top_roadmap(JOB, HasRepo(True), lambda: Svc())                    # 이미 있음 → 안 만듦
        _ensure_top_roadmap(JOB, HasRepo(False), lambda: Svc())                   # 없음 → 만듦
        _ensure_top_roadmap(JOB, object(), lambda: Svc())                         # 확인 못 하는 저장소 → 건너뜀
        self.assertEqual(Svc.calls, 1)


if __name__ == "__main__":
    unittest.main()
