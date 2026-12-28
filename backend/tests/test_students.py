"""학생 API(POST /students/courses, POST /students/login, GET /students/me) 테스트 (DB 없이, 임시 JSON 파일과 가짜 계정 저장소로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_students -v
"""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app.auth.tokens import create_access_token
from app.main import app
from app.repositories.student_repository import JsonStudentRepository
from app.server.api.deps import get_account_repository, get_student_repository
from tests.auth_helpers import FakeAccountRepository, auth_header, patch_jwt_env


def _course(code, name, credits, status="이수", category="전공필수"):
    return {
        "course_code": code, "course_name": name, "credits": credits, "category": category, "status": status,
        "grade": None if status == "수강 중" else "A0", "grade_point": None if status == "수강 중" else 4.0,
    }


SAMPLE = {
    "meta": {},
    "students": [
        {
            "student_id": "2471001", "name": "가나다",
            "semesters": [
                {"year": 1, "semester": 1, "courses": [_course("A1", "과목1", 3), _course("A2", "과목2", 2, category="교양필수")]},
                {"year": 1, "semester": 2, "courses": [_course("B1", "과목3", 3)]},
            ],
        },
        {
            "student_id": "2471002", "name": "라마바",
            "semesters": [{"year": 1, "semester": 1, "courses": [_course("C1", "수강중과목", 3, status="수강 중")]}],
            "completed_through": {"year": 1, "semester": 1, "in_progress": True},
            "entry_department": {"code": "Y030", "name": "AI응용학과"},
            "majors": [{"order": 1, "kind": "학과", "code": "Y030", "name": "AI응용학과"}],
        },
        {
            "student_id": "2471003", "name": "사아자", "college": "IT공과대학",
            "semesters": [{"year": 1, "semester": 1, "courses": [_course("D1", "과목4", 3)]}],
            "completed_through": {"year": 4, "semester": 2, "in_progress": False},
            "entry_department": {"code": None, "name": None},
            "majors": [
                {"order": 2, "kind": "트랙", "code": "V2", "name": "웹공학트랙"},
                {"order": 1, "kind": "트랙", "code": "V1", "name": "빅데이터트랙"},
            ],
        },
    ],
}


class StudentTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        path = Path(self._tmp.name) / "students.json"
        path.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
        self.repo = JsonStudentRepository(path)

    def tearDown(self):
        self._tmp.cleanup()


class JsonStudentRepositoryTest(StudentTestBase):
    def test_courses_keep_semester_order(self):
        student = self.repo.get_student("2471001")
        self.assertEqual([c.semester for c in student.courses], ["1-1", "1-1", "1-2"])
        self.assertEqual([c.code for c in student.courses], ["A1", "A2", "B1"])

    def test_in_progress(self):
        self.assertFalse(self.repo.get_student("2471001").courses[0].in_progress)
        self.assertTrue(self.repo.get_student("2471002").courses[0].in_progress)

    def test_unknown_student_is_none(self):
        self.assertIsNone(self.repo.get_student("9999999"))

    def test_current_semester(self):
        self.assertEqual(JsonStudentRepository._current_semester({}), (1, 1, False))
        self.assertEqual(JsonStudentRepository._current_semester({"year": 1, "semester": 1, "in_progress": True}), (1, 1, False))
        self.assertEqual(JsonStudentRepository._current_semester({"year": 2, "semester": 1, "in_progress": False}), (2, 2, False))
        self.assertEqual(JsonStudentRepository._current_semester({"year": 2, "semester": 2, "in_progress": False}), (3, 1, False))
        self.assertEqual(JsonStudentRepository._current_semester({"year": 4, "semester": 2, "in_progress": False}), (4, 2, True))

    def test_profile_fields(self):
        s = self.repo.get_student("2471003")
        self.assertEqual(s.tracks, ("빅데이터트랙", "웹공학트랙"))       # order 순
        self.assertEqual(s.department, "IT공과대학")                    # 학과 없으면 단과대
        self.assertEqual(self.repo.get_student("2471002").tracks, ())   # 학과 소속은 트랙 없음


class StudentApiTest(StudentTestBase):
    def setUp(self):
        super().setUp()
        patch_jwt_env(self)
        app.dependency_overrides[get_student_repository] = lambda: self.repo
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        super().tearDown()

    def _post(self, json=None, as_student="2471001"):
        sid = (json or {}).get("studentId") if as_student == "same" else as_student
        headers = auth_header(sid) if isinstance(sid, str) and sid else {}
        return self.client.post("/students/courses", json=json, headers=headers)

    def test_ok(self):
        r = self._post({"studentId": "2471001"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["studentId"], "2471001")
        self.assertEqual(body["name"], "가나다")
        self.assertEqual([s["semester"] for s in body["semesters"]], ["1-1", "1-2"])
        self.assertEqual(body["semesters"][0]["courses"][0],
                         {"code": "A1", "name": "과목1", "credits": 3, "category": "전공필수", "inProgress": False})

    def test_in_progress_flag(self):
        body = self._post({"studentId": "2471002"}, as_student="2471002").json()
        self.assertTrue(body["semesters"][0]["courses"][0]["inProgress"])

    def test_unknown_student_404(self):
        r = self._post({"studentId": "9999999"}, as_student="9999999")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["detail"], "학생을 찾을 수 없습니다: 9999999")

    def test_no_token_401(self):
        r = self._post({"studentId": "2471001"}, as_student=None)
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.headers.get("www-authenticate"), "Bearer")

    def test_bad_token_401(self):
        r = self.client.post("/students/courses", json={"studentId": "2471001"},
                             headers={"Authorization": "Bearer not-a-jwt"})
        self.assertEqual(r.status_code, 401)

    def test_other_student_403(self):
        self.assertEqual(self._post({"studentId": "2471002"}, as_student="2471001").status_code, 403)

    def test_bad_body_422(self):
        self.assertEqual(self._post({}).status_code, 422)                      # studentId 없음
        self.assertEqual(self._post({"studentId": 2471001}).status_code, 422)  # 숫자
        self.assertEqual(self._post({"studentId": ""}).status_code, 422)       # 빈 문자열
        self.assertEqual(self._post().status_code, 422)                        # 본문 자체 없음

    def test_old_get_path_removed(self):
        # GET /students/2471001/courses 는 경로 자체가 없어 404 (POST /students/courses 와 모양이 달라 405가 아님)
        self.assertEqual(self.client.get("/students/2471001/courses").status_code, 404)


class LoginApiTest(StudentTestBase):
    def setUp(self):
        super().setUp()
        patch_jwt_env(self)
        self.accounts = FakeAccountRepository(["2471001", "2471002", "2471003"])
        app.dependency_overrides[get_student_repository] = lambda: self.repo
        app.dependency_overrides[get_account_repository] = lambda: self.accounts
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        super().tearDown()

    def _login(self, student_id, password="test1234"):
        return self.client.post("/students/login", json={"studentId": student_id, "password": password})

    PROFILE_2471003 = {
        "studentId": "2471003", "name": "사아자", "department": "IT공과대학",
        "grade": 4, "semester": 2, "finishedAll": True,
        "tracks": {"first": "빅데이터트랙", "second": "웹공학트랙"},
    }

    def test_ok(self):
        r = self._login("2471003")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        token = body.pop("accessToken")
        self.assertEqual(body, {**self.PROFILE_2471003, "tokenType": "bearer", "expiresIn": 7200})
        self.assertEqual(self.accounts.logins, ["2471003"])

        me = self.client.get("/students/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json(), self.PROFILE_2471003)

    def test_token_unlocks_own_courses(self):
        token = self._login("2471001").json()["accessToken"]
        r = self.client.post("/students/courses", json={"studentId": "2471001"},
                             headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(r.status_code, 200)

    def test_me_without_token_401(self):
        self.assertEqual(self.client.get("/students/me").status_code, 401)

    def test_refresh_token(self):
        path = "/students/token/refresh"
        old = create_access_token("2471001", now=datetime.now(timezone.utc) - timedelta(minutes=30))
        res = self.client.post(path, headers={"Authorization": f"Bearer {old}"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual((set(body), body["expiresIn"]), ({"accessToken", "tokenType", "expiresIn"}, 7200))
        self.assertNotEqual(body["accessToken"], old)
        me = self.client.get("/students/me", headers={"Authorization": f"Bearer {body['accessToken']}"})
        self.assertEqual(me.json()["studentId"], "2471001")

        expired = create_access_token("2471001", now=datetime.now(timezone.utc) - timedelta(minutes=121))
        for headers in ({}, {"Authorization": "Bearer x.y.z"}, {"Authorization": f"Bearer {expired}"},
                        auth_header("9999999")):                     # 없음, 위조, 만료, 지워진 계정
            self.assertEqual(self.client.post(path, headers=headers).status_code, 401)

    def test_department_student_has_no_tracks(self):
        body = self._login("2471002").json()
        self.assertIsNone(body["tracks"])
        self.assertEqual((body["grade"], body["semester"]), (1, 1))

    def test_wrong_password_or_unknown_401(self):
        wrong, unknown = self._login("2471001", "wrong"), self._login("9999999")
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())          # 어느 쪽이 틀렸는지 같은 메시지
        self.assertEqual(self.accounts.logins, [])

    def test_missing_jwt_secret_503(self):
        with mock.patch("app.auth.tokens.load_env_value", return_value=""):   # .env에도 없다고 가정
            self.assertEqual(self._login("2471001").status_code, 503)

    def test_bad_body_422(self):
        self.assertEqual(self.client.post("/students/login", json={"studentId": "2471001"}).status_code, 422)
        self.assertEqual(self._login("2471001", "").status_code, 422)


if __name__ == "__main__":
    unittest.main()
