"""로그인 학생용 로드맵 API(POST /roadmap) 테스트 (DB·LLM 없이, 메모리 저장소로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_student_roadmap -v
"""
import unittest

from fastapi.testclient import TestClient

from app.domain.models import Course, Duty, DutyCourseLink, Job, Student, TakenCourse
from app.main import app
from app.server.api.deps import get_build_service, get_repository, get_student_repository
from tests.auth_helpers import auth_header, patch_jwt_env

SEMESTERS = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]
COURSES = {   # 학수번호: (이름, 로드맵 학기 번호)
    "R1": ("안 들은 과목", 1),
    "A1": ("들은 과목", 3),
    "R2": ("자료구조 및 실습", 3),
    "R3": ("영어커뮤니케이션 청취/회화 Ⅱ", 3),
    "R4": ("회로이론 Ⅱ", 4),
    "R5": ("인공지능", 4),
}


def _taken(semester, code, name, category="전공선택", in_progress=False):
    return TakenCourse(semester=semester, code=code, name=name, credits=3, category=category, in_progress=in_progress)


STUDENTS = {
    "S1": Student(id="S1", name="가", courses=(
        _taken("1-1", "A1", "들은 과목", "전공지정(전필)"),
        _taken("1-1", "A2", "영어커뮤니케이션 청취/회화 Ⅰ", "필수교양"),
        _taken("1-2", "A3", "자료구조", "선택필수교양"),
        _taken("1-2", "A4", "회로이론 Ⅰ", "전공기초"),
    )),
    "S2": Student(id="S2", name="나", courses=(_taken("1-1", "A9", "수강중", in_progress=True),)),
    "S3": Student(id="S3", name="다", courses=tuple(_taken(s, f"T{i}", f"이수{i}") for i, s in enumerate(SEMESTERS))),
}


class FakeRepo:
    def find_job(self, name):
        return {"개발자": Job(id="J1", name="개발자"), "새 직업": Job(id="J2", name="새 직업")}.get(name)

    def is_job_processed(self, job_id):
        return job_id == "J1"

    def list_job_duties(self, job_id):
        return [Duty(id="D1", name="직무1"), Duty(id="D2", name="직무2")]

    def list_links(self, duty_ids=None, course_ids=None):
        return [DutyCourseLink(duty_id="D1", course_id="A1", weight=0.8), DutyCourseLink(duty_id="D1", course_id="R5", weight=0.5)]

    def list_courses(self, semester=None):
        return [Course(id=k, name=n, semester="", credit=3, required=False) for k, (n, _) in COURSES.items()]

    def get_job_roadmap(self, job_id):
        return {k: no for k, (_, no) in COURSES.items()}

    def list_job_tracks(self, job_id):
        return ["웹공학트랙", "전자트랙"]


class FakeStudents:
    def get_student(self, student_id):
        return STUDENTS.get(student_id)


class FakeBuilds:
    def __init__(self):
        self.started = []

    def try_start(self, job):
        self.started.append(job.id)
        return True

    def run(self, job):
        pass

    def status(self, job):
        return "processing"


class StudentRoadmapTest(unittest.TestCase):
    def setUp(self):
        self.builds = FakeBuilds()
        patch_jwt_env(self)
        app.dependency_overrides[get_repository] = FakeRepo
        app.dependency_overrides[get_student_repository] = FakeStudents
        app.dependency_overrides[get_build_service] = lambda: self.builds
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def _post(self, student_id="S1", job="개발자"):
        return self.client.post("/roadmap", json={"studentId": student_id, "job": job}, headers=auth_header(student_id))

    def _semesters(self, student_id):
        r = self._post(student_id)
        self.assertEqual(r.status_code, 200)
        return {s["semester"]: s for s in r.json()["semesters"]}

    def test_taken_courses_are_kept_as_is(self):
        sems = self._semesters("S1")
        self.assertTrue(sems["1-1"]["taken"])
        self.assertEqual(sems["1-1"]["credits"], 6)
        self.assertEqual(sems["1-1"]["courses"][0], {
            "id": "A1", "name": "들은 과목", "credit": 3, "required": True, "relevance": "high",
            "kinds": [], "description": "",     # 들은 과목은 학생 데이터 그대로라 courses.json 정보는 비움
            "category": "전공지정(전필)", "in_progress": False,
        })
        self.assertEqual([c["id"] for c in sems["1-1"]["courses"]], ["A1", "A2"])

    def test_required_from_category(self):
        sems = self._semesters("S1")
        self.assertEqual([c["required"] for c in sems["1-1"]["courses"] + sems["1-2"]["courses"]], [True, True, False, False])

    def test_remaining_semesters_from_db_without_taken_courses(self):
        # 2-1은 같은 코드(A1), 같은 내용(자료구조), 영어커뮤니케이션 다른 단계뿐이라 빠지고, 회로이론 Ⅱ는 Ⅰ과 다른 과목이라 남음
        sems = self._semesters("S1")
        self.assertEqual(list(sems), ["1-1", "1-2", "2-2"])
        self.assertFalse(sems["2-2"]["taken"])
        self.assertEqual([c["id"] for c in sems["2-2"]["courses"]], ["R5", "R4"])
        self.assertIsNone(sems["2-2"]["courses"][0]["category"])

    def test_missed_past_course_is_not_included(self):
        ids = [c["id"] for s in self._semesters("S1").values() for c in s["courses"]]
        self.assertNotIn("R1", ids)

    def test_in_progress_semester(self):
        sems = self._semesters("S2")
        self.assertTrue(sems["1-1"]["courses"][0]["in_progress"])
        self.assertEqual(list(sems), ["1-1", "2-1", "2-2"])

    def test_all_semesters_taken(self):
        sems = self._semesters("S3")
        self.assertEqual(list(sems), SEMESTERS)
        self.assertTrue(all(s["taken"] for s in sems.values()))

    def test_duties_and_tracks_from_db(self):
        body = self._post().json()
        self.assertEqual(body["ncs_coverage"], {"covered": 1, "total": 2, "duties": ["직무1"], "missing": ["직무2"]})
        self.assertEqual(body["tracks"], ["웹공학트랙", "전자트랙"])

    def test_unknown_student_does_not_start_build(self):
        self.assertEqual(self._post("없음", "새 직업").status_code, 404)
        self.assertEqual(self.builds.started, [])

    def test_unknown_job_404(self):
        self.assertEqual(self._post(job="없는 직업").status_code, 404)

    def test_unprocessed_job_202(self):
        r = self._post(job="새 직업")
        self.assertEqual((r.status_code, r.json()["status"]), (202, "processing"))
        self.assertEqual(self.builds.started, ["J2"])

    def test_bad_body_422(self):
        for body in ({}, {"job": "개발자"}, {"studentId": "S1"}, {"studentId": 1, "job": "개발자"}, {"studentId": "", "job": "개발자"}):
            self.assertEqual(self.client.post("/roadmap", json=body, headers=auth_header("S1")).status_code, 422)

    def test_requires_own_token(self):
        body = {"studentId": "S1", "job": "개발자"}
        self.assertEqual(self.client.post("/roadmap", json=body).status_code, 401)
        self.assertEqual(self.client.post("/roadmap", json=body, headers=auth_header("S2")).status_code, 403)

    def test_get_returns_full_db_roadmap(self):
        body = self.client.get("/roadmap", params={"job": "개발자"}).json()
        self.assertEqual({c["id"] for s in body["semesters"] for c in s["courses"]}, set(COURSES))
        self.assertFalse(any(s["taken"] for s in body["semesters"]))


if __name__ == "__main__":
    unittest.main()
