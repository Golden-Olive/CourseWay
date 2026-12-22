"""과목 적재(app.course_import)의 JSON 읽기·검증·쓰기 테스트 (DB 없이, 임시 JSON과 가짜 저장소로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_course_import -v
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.course_import import importers
from app.course_import.importers import CourseImporter, department_of
from app.course_import.sources import CoursesJsonSource, parse_target_year
from app.helpers.config import COURSES_JSON


def plan(name="웹프로그래밍", section="A", target_year="2학년", overview="웹 개요", **extra):
    p = {
        "name": name, "section": section, "credit_and_type": "3학점_전공선택", "target_year": target_year,
        "time_room": "월1~2", "professor": "홍길동", "department": "컴퓨터공학부 ",
        "overview": overview, "goal": "목표", "prerequisite": "", "textbook": "교재", "reference": "",
        "grading": {"attendance": "10", "midterm": "30", "final": "30", "assignment": "30",
                    "presentation": "0", "attitude": ""},
        "outcomes": ["웹을 이해한다&#46;", ""],
        "weeks": [{"week": 1, "topic": "소개", "T": "Y", "PT": "", "P": "N", "D": "", "AI": "N", "PBL": "N"}],
        "uses_ai": "Y", "pbl": "N", "english_class": "N", "capstone": "0",
    }
    p.update(extra)
    return p


COURSES = [
    {
        "kwamokcode": "V024001", "kwamokname": "웹프로그래밍", "hakjum": "3",
        "belongs": [
            {"semester": "20261", "major_code": "V024", "major_name": "웹공학트랙", "track": "전공/기타", "isugubun": "전선"},
            {"semester": "20262", "major_code": "V024", "major_name": "웹공학트랙", "track": "전공/기타", "isugubun": "전필"},
            {"semester": "20261", "major_code": "M020", "major_name": "C&C School", "track": "외부/학점인정", "isugubun": "일선"},
        ],
        "plans": {
            "20261000000V0240011": plan(overview="옛 개요"),
            "20262000000V0240012": plan(section="B", target_year="전학년", overview="새 개요"),
        },
    },
    {
        "kwamokcode": "L11E001", "kwamokname": "글쓰기", "hakjum": "2",
        "belongs": [{"semester": "20261", "major_code": "L11E", "major_name": "교양필수", "track": "교양", "isugubun": "교필"}],
        "plans": {"20261000000L11E0011": plan(name="글쓰기", target_year="학년", capstone="1")},
    },
]


class CourseImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "courses.json"

    def importer(self, courses=COURSES):
        self.path.write_text(json.dumps(courses, ensure_ascii=False), encoding="utf-8")
        return CourseImporter(CoursesJsonSource(self.path))

    def load(self, courses=COURSES):
        importer = self.importer(courses)
        catalog = importer.load()
        importer.validate(catalog)
        return catalog

    def changed(self):
        return copy.deepcopy(COURSES)

    def test_courses(self):
        c = self.load()
        self.assertEqual([(r.code, r.credits, r.description) for r in c.courses],
                         [("V024001", 3, "새 개요"), ("L11E001", 2, "웹 개요")])

    def test_memberships_keep_required_category(self):
        c = self.load()
        self.assertEqual([(m.course_code, m.track_code, m.category) for m in c.memberships], [
            ("V024001", "V024", "전공필수"), ("V024001", "M020", "일반선택"), ("L11E001", "L11E", "교양필수")])

    def test_section_conversion(self):
        s = self.load().sections[0]
        self.assertEqual((s.semester, s.section, s.target_year, s.department), ("20261", "A", 2, "컴퓨터공학부"))
        self.assertEqual((s.grade_attendance, s.grade_attitude), (10, 0))
        self.assertEqual((s.uses_ai, s.pbl, s.english_class, s.capstone), (True, False, False, False))
        self.assertEqual(s.outcomes, ("웹을 이해한다.",))
        self.assertEqual(s.weeks, ({"week": 1, "topic": "소개", "t": "Y", "pt": None, "p": "N", "d": None,
                                    "ai": "N", "pbl": "N"},))
        self.assertIsNone(s.prerequisite)

    def test_target_year(self):
        self.assertEqual([parse_target_year(v) for v in ("1학년", "4학년", "전학년", "학년", "")],
                         [1, 4, None, None, None])
        with self.assertRaisesRegex(ValueError, "대상 학년"):
            parse_target_year("7학년")

    def test_real_file(self):
        importer = CourseImporter(CoursesJsonSource(COURSES_JSON))
        c = importer.load()
        importer.validate(c)
        self.assertEqual((len(c.courses), len(c.sections)), (420, 1191))

    def test_unknown_flag(self):
        courses = self.changed()
        courses[0]["plans"]["20261000000V0240011"]["uses_ai"] = "가끔"
        with self.assertRaisesRegex(ValueError, "uses_ai"):
            self.load(courses)

    def test_duplicate_section(self):
        courses = self.changed()
        courses[0]["plans"]["20261000000V0240019"] = plan()
        with self.assertRaisesRegex(ValueError, r"\(과목, 학기, 분반\) 중복"):
            self.load(courses)

    def test_grade_over_100(self):
        courses = self.changed()
        courses[1]["plans"]["20261000000L11E0011"]["grading"]["final"] = "101"
        with self.assertRaisesRegex(ValueError, "성적 비율"):
            self.load(courses)

    def test_department_of(self):
        tracks = {"V024": (1, "트랙"), "V023": (1, "트랙"), "Y030": (2, "학과"), "L11E": (3, "기타")}
        self.assertEqual(department_of(["V024", "V023", "L11E"], tracks), 1)
        self.assertIsNone(department_of(["V024", "Y030"], tracks))
        self.assertIsNone(department_of(["L11E"], tracks))

    def write(self, track_ids):
        importer = self.importer()
        catalog = importer.load()
        repos = {name: mock.MagicMock() for name in
                 ("TrackRepository", "CourseRepository", "CourseTrackRepository", "CourseSectionRepository")}
        repos["TrackRepository"].ids_by_code.return_value = track_ids
        repos["TrackRepository"].departments_by_code.return_value = {
            "V024": (1, "트랙"), "M020": (4, "기타"), "L11E": (3, "기타")}
        repos["CourseRepository"].ids_by_code.return_value = {"V024001": 10, "L11E001": 11}
        patches = [mock.patch.object(importers, n, return_value=r) for n, r in repos.items()]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        importer.write(conn=object(), c=catalog)
        return repos

    def test_write_rows(self):
        repos = self.write({"V024": 1, "M020": 2, "L11E": 3})
        courses = repos["CourseRepository"].upsert_many.call_args.args[0]
        self.assertEqual([(r["code"], r["department_id"]) for r in courses], [("V024001", 1), ("L11E001", None)])
        links = repos["CourseTrackRepository"].upsert_many.call_args.args[0]
        self.assertEqual(links[0], {"course_id": 10, "track_id": 1, "category": "전공필수"})
        sections = repos["CourseSectionRepository"].upsert_many.call_args.args[0]
        self.assertEqual(sections[0]["course_id"], 10)
        self.assertNotIn("course_code", sections[0])
        self.assertEqual(json.loads(sections[0]["outcomes"]), ["웹을 이해한다."])

    def test_write_needs_tracks(self):
        with self.assertRaisesRegex(ValueError, "track_import"):
            self.write({"V024": 1})


if __name__ == "__main__":
    unittest.main()
