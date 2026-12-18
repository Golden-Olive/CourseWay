"""학생 과목 API(POST /students/courses) 테스트 (DB 없이, 임시 JSON 파일로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_students -v
"""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.student_repository import JsonStudentRepository
from app.server.api.deps import get_student_repository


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


class StudentApiTest(StudentTestBase):
    def setUp(self):
        super().setUp()
        app.dependency_overrides[get_student_repository] = lambda: self.repo
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        super().tearDown()

    def _post(self, json=None):
        return self.client.post("/students/courses", json=json)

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
        body = self._post({"studentId": "2471002"}).json()
        self.assertTrue(body["semesters"][0]["courses"][0]["inProgress"])

    def test_unknown_student_404(self):
        r = self._post({"studentId": "9999999"})
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["detail"], "학생을 찾을 수 없습니다: 9999999")

    def test_bad_body_422(self):
        self.assertEqual(self._post({}).status_code, 422)                      # studentId 없음
        self.assertEqual(self._post({"studentId": 2471001}).status_code, 422)  # 숫자
        self.assertEqual(self._post({"studentId": ""}).status_code, 422)       # 빈 문자열
        self.assertEqual(self._post().status_code, 422)                        # 본문 자체 없음

    def test_old_get_path_removed(self):
        # GET /students/2471001/courses 는 경로 자체가 없어 404 (POST /students/courses 와 모양이 달라 405가 아님)
        self.assertEqual(self.client.get("/students/2471001/courses").status_code, 404)


if __name__ == "__main__":
    unittest.main()
