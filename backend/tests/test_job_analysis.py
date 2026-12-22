"""직무분석 API(POST /students/job-analysis) 테스트 (DB 없이, 임시 JSON 파일로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_job_analysis -v
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.repositories.job_analysis_repository import JsonJobAnalysisRepository
from app.server.api import deps
from tests.auth_helpers import auth_header, patch_jwt_env


def _company(company_id, **extra):
    return {
        "id": company_id, "name": "회사", "role": "개발자", "industry": "IT", "website": "https://example.com",
        "description": "설명", "pick": True, "certificates": ["정보처리기사"], "advice": "조언",
        "requirements": [{"id": "20010202", "required": 70}, {"id": "teamwork", "required": 60}],
        **extra,
    }


SAMPLE = {
    "meta": {},
    "students": [
        {
            "student_id": "2471001",
            "profile": {"student_id": "2471001", "name": "가나다", "status": "2학년", "majors": ["트랙1", "트랙2"], "summary": "요약"},
            "competencies": [
                {"id": "20010202", "ncs_code": "20010202", "name": "응용SW엔지니어링", "level": 48, "grid": [0, 1],
                 "evidence_courses": ["A1"]},
            ],
            "common_competencies": [{"id": "teamwork", "name": "협업", "level": 66, "evidence": "동아리"}],
            "owned_certificates": ["ADsP"],
            "companies": [
                _company("c1", recommended_courses=[{"course_code": "B1", "course_name": "과목", "semester": "3-1"}]),
                _company("c2", next_steps=["코딩테스트 대비"]),
            ],
        },
    ],
}


class JobAnalysisTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        path = self.dir / "job_analysis.json"
        path.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
        self.repo = JsonJobAnalysisRepository(path)

    def tearDown(self):
        self._tmp.cleanup()


class JsonJobAnalysisRepositoryTest(JobAnalysisTestBase):
    def test_companies_keep_order(self):
        self.assertEqual([c.id for c in self.repo.get_job_analysis("2471001").companies], ["c1", "c2"])

    def test_optional_fields_default_to_empty(self):
        first, second = self.repo.get_job_analysis("2471001").companies
        self.assertEqual(first.next_steps, ())
        self.assertEqual(second.recommended_courses, ())

    def test_unknown_student_is_none(self):
        self.assertIsNone(self.repo.get_job_analysis("9999999"))


class JobAnalysisApiTest(JobAnalysisTestBase):
    def setUp(self):
        super().setUp()
        patch_jwt_env(self)
        app.dependency_overrides[deps.get_job_analysis_repository] = lambda: self.repo
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        super().tearDown()

    def _post(self, json=None, as_student="2471001"):
        headers = auth_header(as_student) if as_student else {}
        return self.client.post("/students/job-analysis", json=json, headers=headers)

    def test_ok(self):
        r = self._post({"studentId": "2471001"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["studentId"], "2471001")
        self.assertEqual(body["profile"], {"name": "가나다", "status": "2학년", "majors": ["트랙1", "트랙2"], "summary": "요약"})
        self.assertEqual(body["competencies"],
                         [{"id": "20010202", "ncsCode": "20010202", "name": "응용SW엔지니어링", "level": 48, "grid": [0, 1],
                           "evidenceCourses": ["A1"]}])
        self.assertEqual(body["commonCompetencies"], [{"id": "teamwork", "name": "협업", "level": 66, "evidence": "동아리"}])
        self.assertEqual(body["ownedCertificates"], ["ADsP"])

    def test_company(self):
        first, second = self._post({"studentId": "2471001"}).json()["companies"]
        self.assertEqual(first, {
            "id": "c1", "name": "회사", "role": "개발자", "industry": "IT", "website": "https://example.com",
            "description": "설명", "pick": True, "certificates": ["정보처리기사"], "advice": "조언",
            "requirements": [{"id": "20010202", "required": 70}, {"id": "teamwork", "required": 60}],
            "recommendedCourses": [{"code": "B1", "name": "과목", "semester": "3-1"}],
            "nextSteps": [],
        })
        self.assertEqual(second["recommendedCourses"], [])
        self.assertEqual(second["nextSteps"], ["코딩테스트 대비"])

    def test_unknown_student_404(self):
        r = self._post({"studentId": "9999999"}, as_student="9999999")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["detail"], "직무분석 데이터를 찾을 수 없습니다: 9999999")

    def test_no_token_401(self):
        self.assertEqual(self._post({"studentId": "2471001"}, as_student=None).status_code, 401)

    def test_other_student_403(self):
        self.assertEqual(self._post({"studentId": "2471001"}, as_student="2471002").status_code, 403)

    def test_bad_body_422(self):
        self.assertEqual(self._post({}).status_code, 422)                      # studentId 없음
        self.assertEqual(self._post({"studentId": 2471001}).status_code, 422)  # 숫자
        self.assertEqual(self._post({"studentId": ""}).status_code, 422)       # 빈 문자열
        self.assertEqual(self._post().status_code, 422)                        # 본문 자체 없음


class JobAnalysisDbConfigErrorTest(JobAnalysisTestBase):
    """실제 의존성(deps)을 그대로 쓰고 DB 접속 정보만 없다고 가정"""

    def setUp(self):
        super().setUp()
        patch_jwt_env(self)
        deps._job_analysis_repository.cache_clear()
        deps._db_engine.cache_clear()
        self.client = TestClient(app)

    def tearDown(self):
        deps._job_analysis_repository.cache_clear()
        deps._db_engine.cache_clear()
        super().tearDown()

    def test_missing_db_config_503(self):
        with patch("app.repositories.roadmap_repository.create_db_engine", side_effect=RuntimeError("DB 없음")):
            r = self.client.post("/students/job-analysis", json={"studentId": "2471001"}, headers=auth_header("2471001"))
        self.assertEqual(r.status_code, 503)


if __name__ == "__main__":
    unittest.main()
