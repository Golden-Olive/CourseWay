"""로드맵 응답의 추천 트랙·이수구분·설명 테스트 (DB 없이, 임시 courses.json과 메모리 저장소로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_roadmap_kinds -v
"""
import json
import tempfile
import unittest
from pathlib import Path

from app.domain.models import Course, Duty, DutyCourseLink, Job
from app.helpers.config import COURSES_JSON
from app.repositories.course_catalog import JsonCourseCatalog
from app.server.services.roadmap_service import RoadmapService


def _course(code, name, belongs, overview=""):
    return {"kwamokcode": code, "kwamokname": name, "hakjum": "3", "belongs": belongs,
            "plans": {"p1": {"overview": overview}} if overview is not None else {}}


def _b(major, isugubun, track="전공/기타"):
    return {"semester": "20261", "major_code": "X", "major_name": major, "track": track, "isugubun": isugubun}


SAMPLE = [
    _course("A1", "데이터베이스", [_b("모바일소프트웨어트랙", "전선"), _b("웹공학트랙", "전필"), _b("컴퓨터공학부", "전선")],
            "관계형 모델과 SQL&#46; 입니다"),
    _course("A2", "기술과 사회", [_b("교양선택", "선필교", track="교양")]),
    _course("A3", "사고와 표현", [_b("교양필수", "교필", track="교양")]),
    _course("A4", "다른트랙과목", [_b("빅데이터트랙", "MD전선")]),
    _course("A5", "긴설명과목", [_b("웹공학트랙", "전기")], overview="가" * 300),
]


class FakeRepo:
    def __init__(self, tracks):
        self._tracks = tracks

    def find_job(self, name): return Job(id="J1", name=name)
    def list_job_duties(self, job_id): return [Duty(id="D1", name="직무1")]
    def list_links(self, duty_ids=None, course_ids=None): return [DutyCourseLink(duty_id="D1", course_id="A1", weight=0.8)]
    def list_job_tracks(self, job_id): return list(self._tracks)
    def get_job_roadmap(self, job_id): return {"A1": 1, "A2": 1, "A3": 1, "A4": 1, "A5": 1, "ZZ": 1}
    def list_courses(self, semester=None):
        return [Course(id=c["kwamokcode"], name=c["kwamokname"], semester="", credit=3, required=False) for c in SAMPLE]


class RoadmapKindsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        path = Path(self._tmp.name) / "courses.json"
        path.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
        self.catalog = JsonCourseCatalog(path)

    def tearDown(self):
        self._tmp.cleanup()

    def _roadmap(self, tracks):
        res = RoadmapService(FakeRepo(tracks), self.catalog).build_roadmap("직업")
        return res, {c.id: c for c in res.semesters[0].courses}

    def test_tracks_in_response(self):
        res, _ = self._roadmap(["모바일소프트웨어트랙", "웹공학트랙"])
        self.assertEqual(res.tracks, ["모바일소프트웨어트랙", "웹공학트랙"])

    def test_kinds_per_recommended_track(self):
        _, c = self._roadmap(["모바일소프트웨어트랙", "웹공학트랙"])
        self.assertEqual([(k.track, k.type) for k in c["A1"].kinds], [(0, "전선"), (1, "전필")])
        self.assertEqual([(k.track, k.type) for k in c["A5"].kinds], [(1, "전기")])

    def test_liberal_and_outside_tracks(self):
        _, c = self._roadmap(["모바일소프트웨어트랙", "웹공학트랙"])
        self.assertEqual([(k.track, k.type) for k in c["A2"].kinds], [(None, "선필교")])
        self.assertEqual([(k.track, k.type) for k in c["A3"].kinds], [(None, "교필")])
        self.assertEqual([(k.track, k.type) for k in c["A4"].kinds], [(None, "전선")])   # MD전선 → 전선, 추천 트랙 밖

    def test_department_as_recommended_track(self):
        _, c = self._roadmap(["컴퓨터공학부"])
        self.assertEqual([(k.track, k.type) for k in c["A1"].kinds], [(0, "전선")])

    def test_no_tracks(self):
        res, c = self._roadmap([])
        self.assertEqual(res.tracks, [])
        self.assertEqual([(k.track, k.type) for k in c["A1"].kinds], [(None, "전선")])

    def test_description(self):
        _, c = self._roadmap([])
        self.assertEqual(c["A1"].description, "관계형 모델과 SQL. 입니다")     # &#46; 풀기
        self.assertEqual(c["A5"].description, "가" * 300)                       # 길어도 자르지 않음

    def test_without_catalog(self):
        res = RoadmapService(FakeRepo(["웹공학트랙"])).build_roadmap("직업")
        self.assertEqual(res.semesters[0].courses[0].kinds, [])

    def test_real_courses_json(self):
        cat = JsonCourseCatalog(COURSES_JSON)
        self.assertEqual(cat.kinds("V020012", ["모바일소프트웨어트랙", "웹공학트랙"]), [(0, "전선"), (1, "전선")])   # 데이터베이스
        self.assertEqual(cat.kinds("없는코드", ["웹공학트랙"]), [])
        self.assertTrue(cat.description("V020012"))


if __name__ == "__main__":
    unittest.main()
