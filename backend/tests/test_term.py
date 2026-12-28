"""비교과 학기 계산 테스트 (제목 앞 [YYYY-N학기] → 달력 학기, 입학연도 → 학생 기준 학기)

backend 폴더에서: python -m unittest tests.test_term
"""
import unittest

from app.competency.term import admission_year_of, parse_term, student_term, term_text


class ParseTermTest(unittest.TestCase):
    def test_prefix(self):
        self.assertEqual(parse_term("[2026-2학기] 2026-2학기 고시반"), (2026, 2))
        self.assertEqual(term_text("[2025-1학기] 후배 멘토링"), "2025-1")
        self.assertEqual(term_text("[2026-2학기] [재맞고] 커리어로드맵 경진대회"), "2026-2")

    def test_no_prefix_is_none(self):
        for title in (None, "", "후배 멘토링", "2026-2학기 고시반", "[재맞고] 2026-2 커리어로드맵", "[2026-3학기] 제목", "[2026-2] 제목",
                      "제목 [2026-2학기]"):
            self.assertIsNone(parse_term(title), title)
            self.assertIsNone(term_text(title), title)


class StudentTermTest(unittest.TestCase):
    def test_semester_numbers(self):
        cases = {"[2025-1학기] x": (1, 1), "[2025-2학기] x": (1, 2), "[2026-1학기] x": (2, 1), "[2026-2학기] x": (2, 2),
                 "[2027-1학기] x": (3, 1), "[2028-2학기] x": (4, 2)}
        for title, (year, semester) in cases.items():
            t = student_term(title, 2025)
            self.assertEqual((t.year, t.semester), (year, semester), title)
        self.assertEqual(student_term("[2026-2학기] x", 2025).label, "2학년 2학기")

    def test_out_of_range_is_none(self):
        self.assertIsNone(student_term("[2024-2학기] x", 2025))   # 입학 전
        self.assertIsNone(student_term("[2029-1학기] x", 2025))   # 4학년 2학기 이후

    def test_unknown_is_none(self):
        self.assertIsNone(student_term("후배 멘토링", 2025))
        self.assertIsNone(student_term("[2026-2학기] x", None))


class AdmissionYearTest(unittest.TestCase):
    def test_db_value_first_then_student_id(self):
        self.assertEqual(admission_year_of(2024, "2571318"), 2024)
        self.assertEqual(admission_year_of(None, "2571318"), 2025)
        self.assertIsNone(admission_year_of(None, "abc"))
        self.assertIsNone(admission_year_of(None, None))


if __name__ == "__main__":
    unittest.main()
