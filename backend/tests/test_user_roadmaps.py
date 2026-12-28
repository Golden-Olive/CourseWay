"""유저별 로드맵 테스트 (OpenAI·DB 없이, 가짜 기록 저장소)
- 해시, GET /students/me/roadmaps, GET·PUT /students/me/roadmaps/{hash}/courses
- 로그인하고 GET /sangsang/roadmap을 받으면 자동 기록

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_user_roadmaps -v
"""
import unittest
from dataclasses import replace
from datetime import datetime, timedelta

from app.domain.track_combo import roadmap_hash
from app.repositories.user_roadmap_repository import UserRoadmap
from app.server.api.deps import get_user_roadmap_repository, get_user_roadmap_repository_or_none

from .auth_helpers import auth_header, patch_jwt_env
from . import test_sangsang_api
from .test_track_combos import JOB

A, B = "2471001", "2471002"
PATH = "/students/me/roadmaps"


class FakeUserRoadmaps:
    """(학번, 해시) → 기록. DB 저장소와 같은 규칙"""
    def __init__(self):
        self.rows, self.clock = {}, datetime(2026, 12, 28)

    def record_open(self, student_id, job_id, track_codes):
        self.clock += timedelta(minutes=1)
        key = roadmap_hash(job_id, track_codes)
        old = self.rows.get((student_id, key))
        self.rows[student_id, key] = (replace(old, last_opened_at=self.clock) if old else UserRoadmap(
            key, JOB.name, ",".join(sorted(track_codes)), None, self.clock, self.clock))
        return self.rows[student_id, key]

    def list_for(self, student_id):
        return sorted((r for (s, _), r in self.rows.items() if s == student_id), key=lambda r: r.last_opened_at, reverse=True)

    def get(self, student_id, hash_): return self.rows.get((student_id, hash_))

    def course_info(self, codes):
        return {c: v for c, v in {"C1": ("웹기초", 3), "C2": ("DB", 2)}.items() if c in codes}

    def save_courses(self, student_id, hash_, courses):
        if (student_id, hash_) not in self.rows:
            return False
        self.rows[student_id, hash_] = replace(self.rows[student_id, hash_], selected_courses=courses)
        return True


class RoadmapHashTest(unittest.TestCase):
    def test_same_type_same_hash(self):
        self.assertEqual(roadmap_hash("J1", ["T1", "T2"]), roadmap_hash("J1", ["T2", "T1"]))
        self.assertRegex(roadmap_hash("J1", ["D"]), "^[0-9a-f]{64}$")

    def test_different_type_different_hash(self):
        hashes = {roadmap_hash(j, s) for j in ("J1", "J2") for s in (["T1", "T2"], ["T1", "T3"], ["D"])}
        self.assertEqual(len(hashes), 6)


class UserRoadmapsApiTest(unittest.TestCase):
    def setUp(self):
        test_sangsang_api.SangsangApiTest.setUp(self)   # 준비 코드만 빌려 씀
        patch_jwt_env(self)
        self.mine = FakeUserRoadmaps()
        self.app.dependency_overrides[get_user_roadmap_repository] = lambda: self.mine
        self.app.dependency_overrides[get_user_roadmap_repository_or_none] = lambda: self.mine

    def tearDown(self):
        test_sangsang_api.SangsangApiTest.tearDown(self)   # 준비 코드만 빌려 씀

    def open(self, student=None, set_="T1,T2"):
        return self.client.get("/sangsang/roadmap", params={"job": JOB.name, "set": set_},
                               headers=auth_header(student) if student else {})

    def mine_of(self, student):
        return self.client.get(PATH, headers=auth_header(student)).json()

    def test_open_records_once_per_user(self):
        first = self.open(A).json()
        again = self.open(A, "T2,T1").json()                         # 순서가 달라도 같은 로드맵
        other = self.open(B).json()
        self.assertEqual(first["roadmap_hash"], roadmap_hash(JOB.id, ["T1", "T2"]))
        self.assertEqual({again["roadmap_hash"], other["roadmap_hash"]}, {first["roadmap_hash"]})
        self.assertTrue(other["cached"])                             # 본체는 다시 만들지 않고 같이 씀
        self.assertEqual(len(self.mine.rows), 2)                     # 유저마다 1개

    def test_list_is_per_user_recent_first(self):
        self.open(A)
        self.open(A, "T1,T3")
        self.open(B)
        self.assertEqual([r["set"] for r in self.mine_of(A)], ["T1,T3", "T1,T2"])
        self.assertEqual([r["set"] for r in self.mine_of(B)], ["T1,T2"])
        self.assertTrue(self.mine_of(B)[0]["lastOpenedAt"].endswith("Z"))

    def test_guest_and_analyzing_not_recorded(self):
        body = self.open().json()
        self.assertEqual((body["roadmap_hash"], body["selected_courses"]), (None, None))
        self.repo.processed = False
        self.assertEqual(self.open(A).status_code, 202)
        self.assertEqual(self.mine.rows, {})

    def test_record_failure_still_returns_roadmap(self):
        def broken(*_): raise RuntimeError("표 없음")
        self.mine.record_open = broken
        with self.assertLogs("app.server.api.routers.sangsang", "ERROR"):
            r = self.open(A)
        self.assertEqual((r.status_code, r.json()["roadmap_hash"], len(r.json()["semesters"])), (200, None, 8))

    def put(self, student, hash_, courses):
        return self.client.put(f"{PATH}/{hash_}/courses", json={"courses": courses}, headers=auth_header(student))

    def test_save_courses_only_mine(self):
        key = self.open(A).json()["roadmap_hash"]
        self.assertEqual(self.put(B, key, ["C1"]).status_code, 404)  # B는 연 적 없음
        self.open(B)
        self.assertEqual(self.put(A, key, ["C1", "C2", "C1"]).status_code, 204)
        self.assertEqual(self.open(A).json()["selected_courses"], ["C1", "C2"])   # 다시 열어도 남음
        self.assertIsNone(self.open(B).json()["selected_courses"])
        self.assertEqual(self.put(A, key, []).status_code, 204)
        self.assertEqual(self.mine_of(A)[0]["selectedCourses"], [])  # 전부 해제 ≠ 고친 적 없음
        self.assertEqual(self.put(A, key, None).status_code, 204)
        self.assertIsNone(self.mine_of(A)[0]["selectedCourses"])

    def test_get_courses(self):
        key = self.open(A).json()["roadmap_hash"]
        get = lambda student: self.client.get(f"{PATH}/{key}/courses", headers=auth_header(student))
        self.assertEqual(get(A).json(), {"hash": key, "job": JOB.name, "set": "T1,T2", "courses": None})
        self.put(A, key, ["C2", "X9", "C1"])                         # 저장한 순서, 과목 표에 없는 것도 남김
        self.assertEqual(get(A).json()["courses"], [{"code": "C2", "name": "DB", "credits": 2},
                                                    {"code": "X9", "name": None, "credits": None},
                                                    {"code": "C1", "name": "웹기초", "credits": 3}])
        self.put(A, key, [])
        self.assertEqual(get(A).json()["courses"], [])
        self.assertEqual(get(B).status_code, 404)
        self.assertEqual(self.client.get(f"{PATH}/{key}/courses").status_code, 401)
        self.assertEqual(self.client.get(f"{PATH}/abc/courses", headers=auth_header(A)).status_code, 422)

    def test_errors(self):
        key = self.open(A).json()["roadmap_hash"]
        self.assertEqual(self.client.get(PATH).status_code, 401)
        self.assertEqual(self.client.put(f"{PATH}/{key}/courses", json={"courses": []}).status_code, 401)
        self.assertEqual(self.put(A, "abc", []).status_code, 422)
        for bad in (["x" * 21], [""], [1], ["C1"] * 201, "C1"):
            self.assertEqual(self.put(A, key, bad).status_code, 422, bad)
        self.assertEqual(self.client.put(f"{PATH}/{key}/courses", json={}, headers=auth_header(A)).status_code, 422)




if __name__ == "__main__":
    unittest.main()
