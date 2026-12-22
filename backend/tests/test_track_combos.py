"""트랙 조합(#78) 테스트 (OpenAI·DB 없이, 작은 가짜 트랙 표로)
- 조합 뽑기(TrackComboFinder), 추천 이유(ComboExplainer), 저장소(JsonTrackComboStore),
  조합 로드맵(ComboRoadmapBuilder), 직업 분석에 붙인 단계(JobRoadmapBuilder._save_combos)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_track_combos -v
"""
import tempfile
import unittest
from pathlib import Path

from app.batch.combo_explainer import ComboExplainer
from app.batch.combo_roadmap import ComboRoadmapBuilder
from app.batch.job_builder import JobRoadmapBuilder
from app.batch.track_combos import TrackComboFinder
from app.domain.models import Duty, DutyCourseLink, Job, RoadmapCourse
from app.repositories.track_catalog import CatalogCourse, Track, TrackCatalog
from app.repositories.track_combo_store import JsonTrackComboStore

MAJOR, LIBERAL = "전공/기타", "교양"


def catalog() -> TrackCatalog:
    tracks = {"T1": Track("T1", "웹공학트랙", MAJOR), "T2": Track("T2", "모바일트랙", MAJOR),
              "T3": Track("T3", "빅데이터트랙", MAJOR), "L": Track("L", "교양", LIBERAL)}
    courses = {code: CatalogCourse(code, name, 3, year, "") for code, name, year in [
        ("C1", "웹프로그래밍", 2), ("C2", "데이터베이스", 2), ("C3", "모바일프로그래밍", 3),
        ("C4", "데이터마이닝", 3), ("C5", "글쓰기", 1), ("C6", "빅데이터개론", 2)]}
    members = [("C1", "T1", "전필", 1), ("C2", "T1", "전선", 2), ("C2", "T2", "전선", 2), ("C3", "T2", "전기", 1),
               ("C4", "T3", "전선", 1), ("C6", "T3", "전필", 2), ("C5", "L", "교필", 1)]
    return TrackCatalog(tracks, courses, members)


class FakeLLM:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, 0

    def chat(self, prompt, system=""):
        return ""

    def chat_json(self, prompt):
        self.calls += 1
        if self.error:
            raise self.error
        return self.reply or {}


class FakeRepo:
    """직업 분석이 끝난 상태 (직무 → 과목이 저장돼 있음)"""
    duties = [Duty("D1", "응용SW엔지니어링"), Duty("D2", "DB엔지니어링")]
    links = [DutyCourseLink("D1", "C1", 0.5), DutyCourseLink("D1", "C3", 0.2), DutyCourseLink("D2", "C2", 0.4),
             DutyCourseLink("D2", "C4", 0.1)]

    def is_job_processed(self, job_id): return True
    def list_job_duties(self, job_id): return list(self.duties)
    def list_links(self, duty_ids=None, course_ids=None): return [l for l in self.links if not duty_ids or l.duty_id in duty_ids]

    def list_roadmap_courses(self, job_id):
        return [RoadmapCourse(course_id=l.course_id, credit=3, semester_no=None, weight=l.weight) for l in self.links]


JOB = Job(id="J1", name="웹 개발자")
COURSE_DUTIES = {"C1": ["응용SW엔지니어링"], "C2": ["DB엔지니어링"], "C3": ["응용SW엔지니어링"], "C4": ["DB엔지니어링"]}


class TrackComboFinderTest(unittest.TestCase):
    def test_all_pairs_sorted_by_score(self):
        combos = TrackComboFinder(catalog()).find({"C1": 0.5, "C2": 0.4, "C3": 0.2, "C4": 0.1}, COURSE_DUTIES, [])
        self.assertEqual([c.key for c in combos], ["T1+T2", "T1+T3", "T2+T3"])      # 교양(L)은 빠짐
        self.assertEqual([c.rank for c in combos], [1, 2, 3])
        self.assertAlmostEqual(combos[0].score, (0.75 + 0.4) + (0.4 + 0.2))         # 트랙 점수 합 (전필 × 1.5)
        ev = {(e.track_code, e.course_code): e for e in combos[0].evidence}
        self.assertEqual(ev[("T1", "C1")].isu_type, "전필")
        self.assertEqual(ev[("T1", "C1")].duties, ("응용SW엔지니어링",))

    def test_one_track_pairs_with_similar_tracks(self):
        combos = TrackComboFinder(catalog()).find({"C1": 0.5}, COURSE_DUTIES, [])
        self.assertEqual([c.key for c in combos], ["T1+T2"])                       # T2는 C2를 같이 가진 비슷한 트랙
        self.assertIn("비슷한 트랙", combos[0].how)

    def test_track_without_partner_makes_no_set(self):
        combos = TrackComboFinder(catalog()).find({"C6": 0.5}, {}, [])             # T3만 있고 과목을 같이 가진 트랙 없음
        self.assertEqual(combos, [])                                               # 트랙은 2개 세트만

    def test_department_stands_alone_and_ranks_by_score(self):
        cat = catalog()
        cat.tracks["D"] = Track("D", "AI응용학과", MAJOR)
        cat = TrackCatalog(cat.tracks, cat.courses,
                           [("C1", "T1", "전필", 1), ("C2", "T1", "전선", 2), ("C2", "T2", "전선", 2),
                            ("C3", "T2", "전기", 1), ("C1", "D", "전필", 1), ("C2", "D", "전필", 2), ("C3", "D", "전필", 1),
                            ("C4", "D", "전필", 1)])
        combos = TrackComboFinder(cat).find({"C1": 0.5, "C2": 0.4, "C3": 0.2, "C4": 0.1}, COURSE_DUTIES, [])
        # 학과 D = 0.75 + 0.6 + 0.3 + 0.15 = 1.80, 트랙 세트 T1+T2 = (0.75 + 0.4) + (0.4 + 0.2) = 1.75
        self.assertEqual([(c.key, c.kind) for c in combos], [("D", "학과"), ("T1+T2", "트랙")])   # 학과 점수가 더 높아서 1위
        self.assertEqual(combos[0].track_names, ["AI응용학과"])                        # 학과는 1개만
        self.assertNotIn("D", combos[1].track_codes)                               # 학과는 트랙과 짝짓지 않음
        self.assertEqual(combos[1].missing_courses, ["데이터마이닝"])                  # T1+T2에 없는 직업 관련 과목

    def test_missing_courses(self):
        combos = TrackComboFinder(catalog()).find({"C1": 0.5, "C2": 0.4, "C3": 0.2, "C4": 0.1}, COURSE_DUTIES, [])
        self.assertEqual(combos[0].missing_courses, ["데이터마이닝"])                  # T1+T2에 없는 직업 관련 과목

    def test_no_job_courses_no_combos(self):
        self.assertEqual(TrackComboFinder(catalog()).find({}, {}, []), [])


class ComboExplainerTest(unittest.TestCase):
    def setUp(self):
        self.combos = TrackComboFinder(catalog()).find({"C1": 0.5, "C2": 0.4, "C3": 0.2, "C4": 0.1}, COURSE_DUTIES, [])

    def test_llm_reason_and_rule_fallback(self):
        llm = FakeLLM({"items": [{"no": 1, "reason": "웹프로그래밍이 웹공학트랙 전필이고 데이터베이스가 두 트랙에 함께 있어서 응용SW엔지니어링 직무 준비에 잘 맞아 추천해요."}, {"no": 2, "reason": ""}]})
        ComboExplainer(llm).explain(JOB.name, ["응용SW엔지니어링"], self.combos)
        self.assertEqual((self.combos[0].reason_by, self.combos[1].reason_by, self.combos[2].reason_by), ("llm", "rule", "rule"))
        self.assertIn("웹프로그래밍", self.combos[1].reason)                         # 근거 과목으로 만든 문장
        self.assertEqual(llm.calls, 1)                                             # 8개까지 한 번에, 글자 수가 맞아서 고치기 없음
        self.assertTrue(all(65 <= len(c.reason) <= 80 for c in self.combos))       # UI 요청 65~80자 (규칙 문장 포함)

    def test_out_of_range_reason_is_fixed_once(self):
        class TwoStepLLM(FakeLLM):
            def chat_json(self, prompt):
                self.calls += 1
                if self.calls == 1:                                                # 1번째: 너무 짧게 씀
                    return {"items": [{"no": 1, "reason": "짧은 이유예요."}, {"no": 2, "reason": "가" * 120}]}
                return {"items": [{"no": 1, "reason": self.reply}, {"no": 2, "reason": "여전히 짧아요."}]}
        llm = TwoStepLLM(reply=None)
        llm.reply = "웹프로그래밍이 웹공학트랙 전필이고 데이터베이스가 두 트랙에 함께 있어서 응용SW엔지니어링 직무 준비에 잘 맞아 추천해요."
        ComboExplainer(llm).explain(JOB.name, [], self.combos)
        self.assertEqual(llm.calls, 2)                                             # 범위 밖 2개만 한 번 더
        self.assertEqual((self.combos[0].reason_by, self.combos[1].reason_by), ("llm", "rule"))   # 고쳐진 것 / 그래도 밖 → 규칙
        self.assertTrue(all(65 <= len(c.reason) <= 80 for c in self.combos))

    def test_llm_error_still_has_reason(self):
        ComboExplainer(FakeLLM(error=RuntimeError("API 오류"))).explain(JOB.name, [], self.combos)
        self.assertTrue(all(c.reason and c.reason_by == "rule" for c in self.combos))


class StoreAndRoadmapTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = JsonTrackComboStore(Path(self.tmp.name))
        self.combos = TrackComboFinder(catalog()).find({"C1": 0.5, "C2": 0.4, "C3": 0.2, "C4": 0.1}, COURSE_DUTIES, [])
        ComboExplainer(None).explain(JOB.name, [], self.combos)
        self.store.save_combos(JOB.id, self.combos)

    def tearDown(self):
        self.tmp.cleanup()

    def test_store_round_trip(self):
        self.assertTrue(self.store.has_combos(JOB.id))
        self.assertEqual(self.store.list_combos(JOB.id), self.combos)
        self.assertFalse(self.store.has_combos("없는직업"))

    def test_roadmap_built_once_then_read_from_store(self):
        builder = ComboRoadmapBuilder(FakeRepo(), catalog(), self.store)
        calls = []
        original = builder.build
        builder.build = lambda job, key: calls.append(key) or original(job, key)
        first = builder.get_or_build(JOB, "T1+T3")
        second = builder.get_or_build(JOB, "T1+T3")
        self.assertEqual(calls, ["T1+T3"])                                         # 두 번째는 저장한 것
        self.assertEqual(first, second)
        self.assertEqual(set(first.timings), {"compose_plan", "fill", "total"})    # 만들 때 걸린 시간 (빈 학기 채우기 없으면 fill=None)
        self.assertIsNone(first.timings["fill"])
        self.assertEqual(first.track_names, ["웹공학트랙", "빅데이터트랙"])
        for code in ("C1", "C6", "C5"):                                            # 직업 관련 · 고른 트랙 전필 · 교양필수
            self.assertIn(code, first.placements)
        self.assertEqual(first.reasons["C3"], "직업 관련")                         # 고른 트랙 밖이어도 직업 관련 과목은 들어감
        self.assertEqual(sum(len(s["courses"]) for s in first.semesters), len(first.placements))

    def test_new_combos_clear_old_roadmaps(self):
        builder = ComboRoadmapBuilder(FakeRepo(), catalog(), self.store)
        builder.get_or_build(JOB, "T1+T2")
        self.store.save_combos(JOB.id, self.combos)
        self.assertIsNone(self.store.get_combo_roadmap(JOB.id, "T1+T2"))

    def test_unknown_combo(self):
        with self.assertRaises(KeyError):
            ComboRoadmapBuilder(FakeRepo(), catalog(), self.store).get_or_build(JOB, "T2+L")


class JobBuilderComboStepTest(unittest.TestCase):
    def test_combos_saved_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, llm = JsonTrackComboStore(Path(tmp)), FakeLLM({"items": []})
            builder = JobRoadmapBuilder(FakeRepo(), finder=None, linker=None, combo_finder=TrackComboFinder(catalog()),
                                        combo_explainer=ComboExplainer(llm), combo_store=store)
            report = builder.ensure(JOB)
            self.assertEqual([c.key for c in report.combos], ["T1+T2", "T1+T3", "T2+T3"])
            self.assertEqual(store.list_combos(JOB.id)[0].evidence[0].duties, ("응용SW엔지니어링",))
            self.assertTrue(all(report.timings[k] is not None for k in ("combo_find", "combo_explain", "total")))
            again = builder.ensure(JOB)
            self.assertEqual((llm.calls, len(again.combos)), (1, 3))               # 이미 저장 → LLM 다시 안 부름
            self.assertIsNone(again.timings["combo_explain"])                      # 재사용한 단계는 시간 없음

    def test_without_combo_parts_old_behavior(self):
        report = JobRoadmapBuilder(FakeRepo(), finder=None, linker=None).ensure(JOB)
        self.assertEqual(report.combos, [])


if __name__ == "__main__":
    unittest.main()
