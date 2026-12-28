"""비교과 추천 테스트 (가짜 저장소 + 가짜 LLM, DB·OpenAI 없이)

backend 폴더에서: python -m unittest tests.test_extracurricular
"""
import unittest
from datetime import datetime

from fastapi.testclient import TestClient

from app.competency.matching import JobCompetencyScorer, ProgramMatcher
from app.competency.models import Competency, CompetencyScore, Program
from app.competency.recommender import pick_programs
from app.competency.service import ExtracurricularService, StudentNotFound
from app.competency.models import DoneProgram, StudentPrograms
from tests.auth_helpers import auth_header, patch_jwt_env
from app.domain.models import Job

COMPS = [
    Competency("000101", "문서소통능력", "0001", "의사소통능력"),
    Competency("000102", "언어소통능력", "0001", "의사소통능력"),
    Competency("000201", "기초연산능력", "0002", "수리능력"),
    Competency("000301", "사고력", "0003", "문제해결능력"),
    Competency("000701", "디지털활용능력", "0007", "디지털능력"),
]
PROGRAMS = [
    Program(1, "글방", "학습역량강화", 30, "u1", "글쓰기", apply_end=datetime(2026, 12, 30, 15, 0)),
    Program(2, "D-School", "학습역량강화", 30, "u2", "디자인 씽킹"),
    Program(3, "Claude 자격증 과정", "학습역량강화", 80, "u3", "AI 도구"),
    Program(4, "수학 클리닉", "학습역량강화", 10, "u4", "기초 수학"),
]


class FakeRepo:
    def __init__(self):
        self.program_rows: dict[int, list[CompetencyScore]] = {}
        self.job_rows: dict[str, list[CompetencyScore]] = {}

    def list_competencies(self):
        return list(COMPS)

    def list_programs(self):
        return list(PROGRAMS)

    def matched_program_ids(self):
        return set(self.program_rows)

    def program_scores(self):
        return {pid: {s.code: s.score for s in ss} for pid, ss in self.program_rows.items()}

    def job_scores(self, job_code):
        return list(self.job_rows.get(job_code, []))

    def save_program_scores(self, scores):
        self.program_rows.update({k: v for k, v in scores.items() if v})

    def save_job_scores(self, job_code, scores):
        if scores:
            self.job_rows[job_code] = list(scores)


class FakeLLM:
    """프롬프트 종류를 보고 정해진 답을 줌"""
    PROGRAM = {"글방": [("000101", 0.9)], "D-School": [("000301", 0.8), ("000101", 0.3)],
               "Claude 자격증 과정": [("000701", 1.0), ("000301", 0.5)], "수학 클리닉": [("000201", 0.9)]}

    def __init__(self):
        self.calls = 0

    def chat_json(self, prompt):
        self.calls += 1
        if "비교과 프로그램이" in prompt:
            items = []
            for line in prompt.split("프로그램:\n", 1)[1].splitlines():
                if line.startswith("["):
                    no = int(line[1:line.index("]")])
                    title = line[line.index("]") + 2:line.index(" (분류")]
                    items.append({"no": no, "competencies": [{"code": c, "score": s, "reason": "r"}
                                                             for c, s in self.PROGRAM[title]] + [{"code": "999999", "score": 1}]})
            return {"items": items}
        return {"items": [{"code": "000701", "score": 0.95, "reason": "AI 도구를 늘 써요."},
                          {"code": "000301", "score": 0.8, "reason": "문제를 풀어요."},
                          {"code": "000101", "score": 0.6, "reason": "문서를 써요."},
                          {"code": "000201", "score": 0.2}]}


class FakeStudents:
    """학번 → 이수 내역 (DB users + user_programs 대신). 1번 학생: Claude 자격증 과정(번호 3) 이수, 글방은 이름만 맞음"""
    def get(self, student_id):
        if student_id != "1":
            return None
        return StudentPrograms(done_ids=frozenset({3}), done_titles=frozenset({"수학클리닉"}), done_count=5, total=90, goal=800,
                               done=(DoneProgram(3, "Claude 자격증 과정", 80), DoneProgram(None, "수학 클리닉", 10)))


def make_service(llm=None, students=None):
    llm = llm or FakeLLM()
    repo = FakeRepo()
    evidence = lambda code: [("인공지능모델링", ["데이터 수집", "모델 학습"])]
    return ExtracurricularService(repo, ProgramMatcher(llm, batch=3, workers=2),
                                  JobCompetencyScorer(llm, evidence=evidence), students), repo, llm


class MatchingTest(unittest.TestCase):
    def test_program_matcher_parses_and_drops_unknown_codes(self):
        out = ProgramMatcher(FakeLLM(), batch=3, workers=2).match(PROGRAMS, COMPS)
        self.assertEqual(set(out), {1, 2, 3, 4})
        self.assertEqual([s.code for s in out[3]], ["000701", "000301"])        # 높은 순, 999999는 버림
        self.assertTrue(all(s.code != "999999" for ss in out.values() for s in ss))

    def test_job_scorer_fills_missing_with_zero(self):
        scores = JobCompetencyScorer(FakeLLM(), evidence=lambda c: []).score("NG1", "인공지능 개발자", COMPS)
        self.assertEqual(len(scores), len(COMPS))
        self.assertEqual(scores[0].code, "000701")
        self.assertEqual({s.code: s.score for s in scores}["000102"], 0.0)

    def test_llm_failure_gives_empty(self):
        class Broken:
            def chat_json(self, prompt):
                raise RuntimeError("down")
        self.assertEqual(ProgramMatcher(Broken()).match(PROGRAMS, COMPS), {})
        self.assertEqual(JobCompetencyScorer(Broken(), evidence=lambda c: []).score("NG1", "x", COMPS), [])
        self.assertEqual(ProgramMatcher(None).match(PROGRAMS, COMPS), {})


class PickTest(unittest.TestCase):
    def test_areas_and_program_order(self):
        job = [CompetencyScore("000701", 0.95, "AI"), CompetencyScore("000301", 0.8), CompetencyScore("000101", 0.6),
               CompetencyScore("000201", 0.2)]
        prog = {1: {"000101": 0.9}, 2: {"000301": 0.8, "000101": 0.3}, 3: {"000701": 1.0, "000301": 0.5},
                4: {"000201": 0.9}}
        picks = pick_programs(job, COMPS, prog, PROGRAMS, top_areas=3, per_area=15)
        self.assertEqual([p.area_name for p in picks], ["디지털능력", "문제해결능력", "의사소통능력"])
        self.assertEqual([p.id for p, _ in picks[1].programs], [2, 3])          # 0.64 > 0.40
        self.assertEqual([p.id for p, _ in picks[2].programs], [1])             # D-School 0.3은 기준 미만
        self.assertEqual(picks[0].reason, "AI")
        self.assertEqual(picks[0].competency, "디지털활용능력")

    def test_area_without_programs_is_skipped(self):
        job = [CompetencyScore("000102", 0.99), CompetencyScore("000201", 0.5)]
        picks = pick_programs(job, COMPS, {4: {"000201": 0.9}}, PROGRAMS)
        self.assertEqual([p.area_name for p in picks], ["수리능력"])

    def test_ties_by_point(self):
        job = [CompetencyScore("000701", 1.0)]
        picks = pick_programs(job, COMPS, {2: {"000701": 0.5}, 3: {"000701": 0.5}}, PROGRAMS)
        self.assertEqual([p.id for p, _ in picks[0].programs], [3, 2])          # 같은 점수면 포인트 높은 순


class ServiceTest(unittest.TestCase):
    def test_lazy_then_cached(self):
        service, repo, llm = make_service()
        job = Job(id="NG1", name="인공지능 개발자")
        first = service.recommend(job)
        calls = llm.calls
        self.assertEqual(set(repo.program_rows), {1, 2, 3, 4})
        self.assertIn("NG1", repo.job_rows)
        self.assertEqual(first.abilities[0].area_name, "디지털능력")
        self.assertEqual((first.total, first.goal), (0, 800))
        service.recommend(job)
        self.assertEqual(llm.calls, calls)                                       # 두 번째는 AI 안 부름

    def test_only_new_programs_matched(self):
        service, repo, llm = make_service()
        repo.program_rows = {1: [CompetencyScore("000101", 0.9)], 2: [CompetencyScore("000301", 0.8)]}
        self.assertEqual(service.ensure_programs(), 2)
        self.assertEqual(service.ensure_programs(), 0)

    def test_student_done_and_total(self):
        service, _, _ = make_service(students=FakeStudents())
        result = service.recommend(Job(id="NG1", name="인공지능 개발자"), "1")
        self.assertEqual((result.total, result.goal, result.done_count), (90, 800, 5))
        self.assertEqual(result.done_ids, {3, 4})                               # 3: 번호로, 4(수학 클리닉): 이름으로
        with self.assertRaises(StudentNotFound):
            service.recommend(Job(id="NG1", name="인공지능 개발자"), "nobody")


class ApiTest(unittest.TestCase):
    def setUp(self):
        from app.main import app
        from app.server.api import deps

        class Repo:
            def find_job(self, name):
                return Job(id="NG1", name=name) if name == "인공지능 개발자" else None

        patch_jwt_env(self)
        self.service, _, _ = make_service(students=FakeStudents())
        app.dependency_overrides[deps.get_repository] = lambda: Repo()
        app.dependency_overrides[deps.get_extracurricular_service] = lambda: self.service
        self.app = app
        self.client = TestClient(app)

    def tearDown(self):
        self.app.dependency_overrides.clear()

    def test_response_shape(self):
        res = self.client.get("/extracurricular", params={"job": "인공지능 개발자"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["goal"], 800)
        names = [a["name"] for a in body["abilities"]]
        self.assertEqual(names, ["디지털능력", "문제해결능력", "의사소통능력"])
        글방 = next(p for a in body["abilities"] for p in a["programs"] if p["id"] == 1)
        self.assertEqual(글방["applyEnd"], "2026-12-31T00:00")                  # UTC 15시 → 한국 0시
        self.assertEqual(set(글방), {"id", "title", "point", "done", "type", "summary", "applyEnd",
                                    "runStart", "runEnd", "url", "score", "term", "studentTerm"})

    def test_token_gives_own_record(self):
        guest = self.client.get("/extracurricular", params={"job": "인공지능 개발자"}).json()
        self.assertEqual((guest["total"], guest["doneCount"], guest["donePrograms"]), (0, 0, []))
        self.assertFalse(any(p["done"] for a in guest["abilities"] for p in a["programs"]))
        res = self.client.get("/extracurricular", params={"job": "인공지능 개발자"}, headers=auth_header("1"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.json()["total"], res.json()["doneCount"]), (90, 5))   # 개수는 목록 밖 이수까지
        none = {"type": None, "summary": None, "runStart": None, "runEnd": None, "term": None, "studentTerm": None}
        self.assertEqual(res.json()["donePrograms"], [{"id": 3, "title": "Claude 자격증 과정", "point": 80, "end": None, **none},
                                                      {"id": None, "title": "수학 클리닉", "point": 10, "end": None, **none}])
        done = {p["id"] for a in res.json()["abilities"] for p in a["programs"] if p["done"]}
        self.assertEqual(done, {3})                                              # 화면 3칸에 나온 것 중 이수한 것
        other = self.client.get("/extracurricular", params={"job": "인공지능 개발자", "studentId": "1"}).json()
        self.assertEqual(other["total"], 0)                                      # 주소의 학번은 무시 (토큰만 씀)

    def test_errors(self):
        self.assertEqual(self.client.get("/extracurricular", params={"job": "없는 직업"}).status_code, 404)
        self.assertEqual(self.client.get("/extracurricular").status_code, 422)
        bad = self.client.get("/extracurricular", params={"job": "인공지능 개발자"},
                              headers={"Authorization": "Bearer not-a-token"})
        self.assertEqual(bad.status_code, 401)
        gone = self.client.get("/extracurricular", params={"job": "인공지능 개발자"}, headers=auth_header("nobody"))
        self.assertEqual(gone.status_code, 404)


if __name__ == "__main__":
    unittest.main()
