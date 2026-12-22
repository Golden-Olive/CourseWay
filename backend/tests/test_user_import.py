"""가상 학생·직무분석 적재(app.user_import)의 JSON 읽기·검증·쓰기 테스트 (DB 없이, 임시 JSON과 가짜 저장소로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_user_import -v
"""
import copy
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from app.auth.passwords import verify_password
from app.helpers.config import JOB_ANALYSIS_JSON, STUDENTS_JSON
from app.user_import import importers
from app.user_import.importers import UserImporter
from app.user_import.sources import FakeUserJsonSource, admission_year, completed_semesters, parse_period


def _course(code, status="이수"):
    return {"course_code": code, "course_name": f"과목{code}", "credits": 3, "category": "전공선택", "status": status,
            "grade": None if status == "수강 중" else "A0", "grade_point": None if status == "수강 중" else 4.0}


STUDENTS = {"students": [
    {
        "student_id": "2471001", "name": "가나다", "college": "IT공과대학", "enrollment_status": "재학",
        "cumulative_gpa": 3.5,
        "completed_through": {"year": 1, "semester": 2, "completed_semesters": 2, "in_progress": False},
        "majors": [{"order": 2, "kind": "트랙", "code": "V2", "name": "트랙2"},
                   {"order": 1, "kind": "트랙", "code": "V1", "name": "트랙1"}],
        "semesters": [{"year": 1, "semester": 1, "courses": [_course("A1"), _course("A2")]},
                      {"year": 1, "semester": 2, "courses": [_course("B1")]}],
        "certificates": [{"name": "ADsP", "issuer": "기관", "acquired": "1학년 겨울방학"}],
        "extracurricular_programs": [{"name": "특강", "points": 20, "period": "2026-03-02~2026-06-21", "completed": True}],
    },
    {
        "student_id": "2671002", "name": "라마바", "college": "IT공과대학",
        "completed_through": {"year": 1, "semester": 1, "completed_semesters": 0, "in_progress": True},
        "majors": [{"order": 1, "kind": "학과", "code": "Y030", "name": "AI응용학과"}],
        "semesters": [{"year": 1, "semester": 1, "courses": [_course("C1", status="수강 중")]}],
    },
]}

JOBS = {"students": [{
    "student_id": "2471001",
    "profile": {"name": "가나다", "status": "1학년 2학기까지 이수", "majors": ["트랙1", "트랙2"], "summary": "요약"},
    "competencies": [{"id": "20010202", "ncs_code": "20010202", "name": "응용SW", "level": 48, "grid": [0, 1],
                      "evidence_courses": ["A1", "A1", "ZZ9"]}],
    "common_competencies": [{"id": "teamwork", "name": "협업", "level": 60, "evidence": "팀플"}],
    "owned_certificates": ["ADsP"],
    "companies": [{"id": "c1", "name": "회사", "role": "개발자", "industry": "IT", "website": "https://e.com",
                   "description": "설명", "pick": True, "certificates": ["정보처리기사"], "advice": "조언",
                   "requirements": [{"id": "20010202", "required": 70}],
                   "recommended_courses": [{"course_code": "B1", "course_name": "과목B1", "semester": "3-1"}]}],
}]}


class UserImportTestBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def source(self, students=STUDENTS, jobs=JOBS):
        sp, jp = self.dir / "students.json", self.dir / "jobs.json"
        sp.write_text(json.dumps(students, ensure_ascii=False), encoding="utf-8")
        jp.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        return FakeUserJsonSource(sp, jp)

    def records(self, students=STUDENTS, jobs=JOBS):
        importer = UserImporter(self.source(students, jobs))
        records = importer.load()
        importer.validate(records)
        return records


class SourceTest(UserImportTestBase):
    def test_helpers(self):
        self.assertEqual(admission_year("2471256"), 2024)
        self.assertIsNone(admission_year("ab"))
        self.assertEqual(completed_semesters({}), 0)
        self.assertEqual(completed_semesters({"year": 1, "semester": 1, "in_progress": True}), 0)
        self.assertEqual(completed_semesters({"year": 2, "semester": 2}), 4)
        self.assertEqual(completed_semesters({"year": 4, "semester": 2}), 8)
        self.assertEqual(parse_period("2026-03-02~2026-06-21"), (date(2026, 3, 2), date(2026, 6, 21)))
        self.assertEqual(parse_period("상시"), (None, None))

    def test_student_fields(self):
        first, second = self.records()
        self.assertEqual([m.code for m in first.majors], ["V1", "V2"])              # order 순
        self.assertEqual([m.priority for m in first.majors], [1, 2])
        self.assertEqual((first.completed_semesters, first.current_semester_no), (2, 3))
        self.assertEqual([(c.semester_no, c.code) for c in first.courses], [(1, "A1"), (1, "A2"), (2, "B1")])
        self.assertEqual(first.programs[0].period_end, date(2026, 6, 21))
        self.assertEqual((second.completed_semesters, second.current_semester_no), (0, 1))
        self.assertTrue(second.courses[0].in_progress)
        self.assertIsNone(second.courses[0].grade)
        self.assertIsNone(second.job_analysis)

    def test_job_analysis_attached(self):
        ja = self.records()[0].job_analysis
        self.assertEqual(ja.competencies[0].grid_row, 0)
        self.assertEqual(ja.matches[0].recommended_courses[0].semester_no, 5)
        self.assertEqual(ja.matches[0].requirements, (("20010202", 70),))

    def test_job_for_unknown_student(self):
        jobs = copy.deepcopy(JOBS)
        jobs["students"][0]["student_id"] = "0000000"
        with self.assertRaisesRegex(ValueError, "학생 데이터에 없는 학번"):
            self.records(jobs=jobs)

    def test_mismatched_profile(self):
        for key, value, msg in (("owned_certificates", ["다른 자격증"], "owned_certificates"),
                                ("profile", {**JOBS["students"][0]["profile"], "majors": ["트랙2", "트랙1"]}, "전공")):
            jobs = copy.deepcopy(JOBS)
            jobs["students"][0][key] = value
            with self.assertRaisesRegex(ValueError, msg):
                self.records(jobs=jobs)

    def test_completed_semesters_mismatch(self):
        students = copy.deepcopy(STUDENTS)
        students["students"][0]["completed_through"]["completed_semesters"] = 5
        with self.assertRaisesRegex(ValueError, "completed_semesters"):
            self.records(students=students)

    def test_duplicate_student_id(self):
        students = copy.deepcopy(STUDENTS)
        students["students"][1]["student_id"] = "2471001"
        with self.assertRaisesRegex(ValueError, "학번 중복"):
            self.records(students=students, jobs={"students": []})

    def test_company_conflict(self):
        jobs = copy.deepcopy(JOBS)
        other = copy.deepcopy(jobs["students"][0])
        other.update(student_id="2671002", profile={"name": "라마바", "status": "s", "majors": ["AI응용학과"]},
                     owned_certificates=[])
        other["companies"][0]["description"] = "다른 설명"
        jobs["students"].append(other)
        with self.assertRaisesRegex(ValueError, "기업 c1"):
            self.records(jobs=jobs)

    def test_real_files(self):
        if not (STUDENTS_JSON.exists() and JOB_ANALYSIS_JSON.exists()):
            self.skipTest("input 폴더에 가상 데이터 파일이 없음")
        importer = UserImporter(FakeUserJsonSource(STUDENTS_JSON, JOB_ANALYSIS_JSON))
        records = importer.load()
        importer.validate(records)
        self.assertEqual(len(records), 4)
        self.assertTrue(all(r.job_analysis for r in records))


class WriteTest(UserImportTestBase):
    """DB 대신 저장소를 가짜(mock)로 바꿔서 쓰기 순서·값만 확인"""

    def run_write(self, existing=(), reset=False, tracks=None):
        records = self.records()
        lookup = mock.MagicMock()
        lookup.tracks_by_code.return_value = tracks or {"V1": (11, 1), "V2": (12, 1), "Y030": (13, 2)}
        lookup.course_ids.return_value = {"A1": 101, "A2": 102, "B1": 103}
        lookup.program_ids.return_value = {}
        users = mock.MagicMock()
        users.existing_login_ids.return_value = set(existing)
        users.upsert.side_effect = lambda row: {"2471001": 1, "2671002": 2}[row["login_id"]]
        details, jobs, companies = mock.MagicMock(), mock.MagicMock(), mock.MagicMock()
        companies.upsert_many.return_value = {"c1": 7}
        jobs.insert_match.return_value = 99
        with mock.patch.multiple(importers, LookupRepository=lambda c: lookup, UserRepository=lambda c: users,
                                 UserDetailRepository=lambda c: details, JobAnalysisRepository=lambda c: jobs,
                                 CompanyRepository=lambda c: companies):
            importer = UserImporter(self.source(), password="pw-for-test", reset_password=reset)
            importer.write(object(), records)
        return importer, users, details, jobs

    def test_write_values(self):
        importer, users, details, jobs = self.run_write()
        first_user = users.upsert.call_args_list[0].args[0]
        self.assertEqual(first_user["department_id"], 1)
        self.assertEqual(first_user["current_semester_no"], 3)
        self.assertTrue(verify_password("pw-for-test", first_user["password_hash"]))
        self.assertNotIn("pw-for-test", json.dumps(first_user, default=str))

        tracks = details.replace_tracks.call_args_list[0].args[1]
        self.assertEqual([(t["track_id"], t["priority"]) for t in tracks], [(11, 1), (12, 2)])
        courses = details.replace_courses.call_args_list[0].args[1]
        self.assertEqual([(c["course_code"], c["course_id"], c["taken_year"], c["taken_term"]) for c in courses],
                         [("A1", 101, 2024, "1"), ("A2", 102, 2024, "1"), ("B1", 103, 2024, "2")])

        self.assertEqual(jobs.delete.call_count, 2)                           # 직무분석 없는 학생도 지움
        evidence = jobs.insert_competencies.call_args.args[1]
        self.assertEqual([(e["course_code"], e["course_id"]) for e in evidence], [("A1", 101), ("ZZ9", None)])
        match = jobs.insert_match.call_args.args[0]
        self.assertEqual((match["company_id"], match["certificates"]), (7, ["정보처리기사"]))
        reqs, recs = jobs.insert_match_details.call_args.args
        self.assertEqual(reqs[0]["match_id"], 99)
        self.assertEqual(recs[0]["semester_no"], 5)
        self.assertEqual(importer.stats["new_users"], 2)

    def test_existing_user_password_kept_unless_reset(self):
        _, users, _, _ = self.run_write(existing={"2471001"})
        users.reset_password.assert_not_called()
        _, users, _, _ = self.run_write(existing={"2471001"}, reset=True)
        self.assertEqual(users.reset_password.call_count, 1)

    def test_missing_track_code(self):
        with self.assertRaisesRegex(ValueError, "track_import"):
            self.run_write(tracks={"V1": (11, 1)})


if __name__ == "__main__":
    unittest.main()
