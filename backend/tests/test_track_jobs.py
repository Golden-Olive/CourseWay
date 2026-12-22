"""트랙 선택 → 직업 추천 테스트 (OpenAI·DB 없이, 작은 가짜 트랙 표·그래프로)
- 세트 규칙(트랙 2개 / 학과 1개), 직업 찾기(TrackJobFinder), 추천 이유(TrackJobExplainer),
  추천 저장·재사용(TrackJobRecommender + JsonTrackComboStore), (직업, 세트) 로드맵(get_or_build_for_tracks),
  상상로드 서비스(SangsangRoadService: 두 흐름이 같은 입구, 직업 분석은 로드맵을 미리 안 만듦)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_track_jobs -v
"""
import tempfile
import unittest
from pathlib import Path

from app.batch.combo_explainer import ComboExplainer
from app.batch.combo_roadmap import ComboRoadmapBuilder
from app.batch.job_builder import BuildReport, JobRoadmapBuilder
from app.batch.job_explainer import TrackJobExplainer
from app.batch.track_combos import TrackComboFinder
from app.batch.track_job_flow import TrackJobRecommender
from app.batch.track_jobs import TrackJobFinder, TrackSelectionError
from app.repositories.track_catalog import Track, TrackCatalog
from app.repositories.track_combo_store import JsonTrackComboStore
from app.roadmap.service import JobAnalysisFailed, SangsangRoadService

from .test_track_combos import COURSE_DUTIES, JOB, MAJOR, FakeLLM, FakeRepo, catalog


def catalog_with_department() -> TrackCatalog:
    cat = catalog()
    tracks = {**cat.tracks, "D": Track("D", "AI응용학과", MAJOR)}
    members = [("C1", "T1", "전필", 1), ("C2", "T1", "전선", 2), ("C2", "T2", "전선", 2), ("C3", "T2", "전기", 1),
               ("C4", "T3", "전선", 1), ("C6", "T3", "전필", 2), ("C5", "L", "교필", 1), ("C3", "D", "전필", 1)]
    return TrackCatalog(tracks, cat.courses, members)


class FakeGraph:
    """과목 → [(직업 코드, 직업 이름, 직무 코드, 직무 이름, 기여도)]"""
    LINKS = {
        "C1": [("J1", "웹 개발자", "A", "응용SW엔지니어링", 0.5)],
        "C2": [("J1", "웹 개발자", "B", "DB엔지니어링", 0.4), ("J2", "앱 개발자", "C", "모바일앱개발", 0.2)],
        "C3": [("J2", "앱 개발자", "C", "모바일앱개발", 0.3), ("J3", "DB에 없는 직업", "C", "모바일앱개발", 0.9)],
    }

    def job_links_of_course(self, course_code):
        return list(self.LINKS.get(course_code, []))


def finder(known=None) -> TrackJobFinder:
    return TrackJobFinder(catalog_with_department(), FakeGraph(), known_jobs=known)


class TrackSelectionTest(unittest.TestCase):
    def test_two_tracks_or_one_department(self):
        self.assertEqual(finder().check(["T2", "T1"]), ["T1", "T2"])              # 순서와 상관없이 같은 세트
        self.assertEqual(finder().check(["D"]), ["D"])

    def test_wrong_selections(self):
        for codes in (["T1"], ["T1", "D"], ["T1", "T2", "T3"], ["T1", "없음"], ["L", "T1"], []):
            with self.assertRaises(TrackSelectionError, msg=codes):
                finder().check(codes)


class TrackJobFinderTest(unittest.TestCase):
    def test_jobs_sorted_by_score_with_evidence(self):
        jobs = finder({"J1", "J2"}).find(["T1", "T2"])
        self.assertEqual([(m.job_id, m.rank) for m in jobs], [("J1", 1), ("J2", 2)])   # J3는 DB에 없는 직업이라 뺌
        self.assertAlmostEqual(jobs[0].score, 0.5 * 1.5 + 0.4)                    # C1은 웹공학트랙 전필 → × 1.5
        self.assertAlmostEqual(jobs[1].score, 0.2 + 0.3)
        ev = {e.course_code: e for e in jobs[0].evidence}
        self.assertEqual((ev["C1"].isu_type, ev["C1"].duties), ("전필", ("응용SW엔지니어링",)))

    def test_department_alone(self):
        jobs = finder({"J1", "J2"}).find(["D"])
        self.assertEqual([(m.job_id, m.score) for m in jobs], [("J2", 0.45)])     # 학과 전필 C3 → 0.3 × 1.5

    def test_no_known_filter_keeps_all(self):
        self.assertIn("J3", [m.job_id for m in finder().find(["T1", "T2"])])


class TrackJobExplainerTest(unittest.TestCase):
    def test_llm_reason_and_rule_fallback(self):
        jobs = finder({"J1", "J2"}).find(["T1", "T2"])
        llm = FakeLLM({"items": [{"no": 1, "reason": "웹공학트랙의 웹프로그래밍과 데이터베이스가 웹 개발자의 응용SW엔지니어링 직무에 바로 쓰여서 이 직업을 먼저 추천했어요."}]})
        TrackJobExplainer(llm).explain(["웹공학트랙", "모바일트랙"], jobs)
        self.assertEqual([m.reason_by for m in jobs], ["llm", "rule"])
        self.assertIn("앱 개발자", jobs[1].reason)                                # 근거로 만든 문장
        self.assertTrue(all(65 <= len(m.reason) <= 80 for m in jobs))             # UI 요청 65~80자
        TrackJobExplainer(FakeLLM(error=RuntimeError("API 오류"))).explain(["웹공학트랙"], jobs)
        self.assertTrue(all(m.reason and m.reason_by == "rule" for m in jobs))


class TrackJobRecommenderTest(unittest.TestCase):
    def test_saved_once_then_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            llm, store = FakeLLM({"items": []}), JsonTrackComboStore(Path(tmp))
            rec = TrackJobRecommender(catalog_with_department(), finder({"J1", "J2"}), TrackJobExplainer(llm), store)
            first = rec.recommend(["T2", "T1"])
            self.assertEqual((first.cached, first.track_names, len(first.matches)), (False, ["웹공학트랙", "모바일트랙"], 2))
            self.assertIsNotNone(first.timings["explain"])
            again = rec.recommend(["T1", "T2"])
            self.assertEqual((again.cached, llm.calls), (True, 1))                 # 저장한 것 → LLM 다시 안 부름
            self.assertIsNone(again.timings["explain"])
            self.assertEqual([m.reason for m in again.matches], [m.reason for m in first.matches])
            self.assertTrue(again.matches[0].evidence)                            # 근거는 다시 붙음

    def test_wrong_selection_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = TrackJobRecommender(catalog_with_department(), finder(), TrackJobExplainer(None), JsonTrackComboStore(Path(tmp)))
            with self.assertRaises(TrackSelectionError):
                rec.recommend(["T1"])


class RoadmapForTracksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = JsonTrackComboStore(Path(self.tmp.name))
        combos = TrackComboFinder(catalog()).find({"C1": 0.5, "C2": 0.4, "C3": 0.2, "C4": 0.1}, COURSE_DUTIES, [])
        ComboExplainer(None).explain(JOB.name, [], combos)
        self.store.save_combos(JOB.id, [c for c in combos if c.key != "T2+T3"])   # T2+T3는 직업 쪽에 없는 세트
        self.builder = ComboRoadmapBuilder(FakeRepo(), catalog(), self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_in_job_combos_is_same_roadmap(self):
        self.assertEqual(self.builder.get_or_build_for_tracks(JOB, ["T2", "T1"]), self.builder.get_or_build(JOB, "T1+T2"))

    def test_set_not_in_job_combos_is_appended_and_saved(self):
        roadmap = self.builder.get_or_build_for_tracks(JOB, ["T3", "T2"])
        combos = self.store.list_combos(JOB.id)
        self.assertEqual((combos[-1].key, combos[-1].rank), ("T2+T3", 3))         # 맨 뒤 순위로 붙음
        self.assertTrue(roadmap.stored)
        self.assertEqual(self.store.get_combo_roadmap(JOB.id, "T2+T3").placements, roadmap.placements)

    def test_rank_limit_builds_without_saving(self):
        self.store.append_combo = lambda job_id, combo: None                      # DB 순위 한도에 걸린 경우
        roadmap = self.builder.get_or_build_for_tracks(JOB, ["T3", "T2"])
        self.assertFalse(roadmap.stored)
        self.assertTrue(roadmap.placements)
        self.assertIsNone(self.store.get_combo_roadmap(JOB.id, "T2+T3"))


class ServiceTest(unittest.TestCase):
    """상상로드 서비스 (Facade): 직업 분석 → (직업, 세트) 로드맵, 두 흐름이 같은 입구"""
    class FakeJobs:
        def __init__(self, failed=()):
            self.failed, self.calls = list(failed), 0

        def ensure(self, job):
            self.calls += 1
            return BuildReport(job=job.name, cached=not self.failed, failed=self.failed)

    class Repo(FakeRepo):
        def find_job(self, name): return JOB if name == JOB.name else None
        def save_job_roadmap(self, *a, **k): raise AssertionError("직업 분석이 로드맵을 미리 저장하면 안 됨")

    def service(self, store, jobs=None):
        repo = self.Repo()
        return SangsangRoadService(repo, catalog(), jobs or self.FakeJobs(), ComboRoadmapBuilder(repo, catalog(), store),
                                   TrackJobRecommender(catalog_with_department(), finder({"J1", "J2"}), TrackJobExplainer(None), store),
                                   store)

    def test_key_and_codes_are_same_roadmap(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = JsonTrackComboStore(Path(tmp))
            store.save_combos(JOB.id, TrackComboFinder(catalog()).find({"C1": 0.5, "C2": 0.4, "C3": 0.2}, COURSE_DUTIES, []))
            jobs = self.FakeJobs()
            svc = self.service(store, jobs)
            _, by_key = svc.get_set_roadmap(JOB, "T1+T2")                       # 직업 쪽: 세트 키
            _, by_codes = svc.get_set_roadmap(JOB, ["T2", "T1"])                 # 트랙 쪽: 트랙 코드
            self.assertEqual((by_key.combo_key, by_key.placements), (by_codes.combo_key, by_codes.placements))
            self.assertEqual(jobs.calls, 2)                                      # 로드맵 전에 매번 분석 확인 (재사용)
            self.assertIsNotNone(svc.saved_set_roadmap(JOB, ["T1", "T2"]))
            self.assertIsNone(svc.saved_set_roadmap(JOB, ["T1", "T3"]))         # 안 만든 세트는 저장된 것 없음

    def test_failed_analysis_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = self.service(JsonTrackComboStore(Path(tmp)), self.FakeJobs(failed=["DB엔지니어링"]))
            with self.assertRaises(JobAnalysisFailed):
                svc.get_set_roadmap(JOB, ["T1", "T2"])

    def test_find_job_and_recommend(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = self.service(JsonTrackComboStore(Path(tmp)))
            self.assertEqual(svc.find_job(JOB.name), JOB)
            with self.assertRaises(KeyError):
                svc.find_job("없는 직업")
            self.assertEqual([m.job_id for m in svc.recommend_jobs("T1+T2").matches], ["J1", "J2"])

    def test_job_analysis_does_not_save_roadmap(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, llm = JsonTrackComboStore(Path(tmp)), FakeLLM({"items": []})
            report = JobRoadmapBuilder(self.Repo(), finder=None, linker=None, combo_finder=TrackComboFinder(catalog()),
                                       combo_explainer=ComboExplainer(llm), combo_store=store).ensure(JOB)
            self.assertTrue(report.combos)                                       # 세트는 저장
            self.assertEqual(report.tracks, report.combos[0].track_names)        # 1위 세트 이름만 알려 줌
            self.assertIsNone(report.timings["default_roadmap"])                 # 로드맵은 안 만듦 (Repo.save_job_roadmap이면 실패)


if __name__ == "__main__":
    unittest.main()
