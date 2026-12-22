"""비교과 프로그램 적재(app.program_import)의 CSV 읽기·검증 테스트 (DB 없이, 임시 CSV로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_program_import -v
"""
import csv
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from app.program_import.importers import ProgramImporter
from app.program_import.sources import HsportalCsvProgramSource

ROW = {
    "id": "100", "status_filter": "open/wait", "title": "글쓰기 상담", "url": "https://example.com/100",
    "department": "교육혁신처", "department_sub": "", "category": "학습역량강화", "category_sub": "특강·워크숍",
    "contact_email": "a@example.com", "contact_phone": "02-000-0000", "place": " ", "target": "재학생", "grade": "",
    "apply_start": "2026.12.28 08:00", "apply_end": "2026.12.29 10:00",
    "run_start": "2027.01.01 00:00", "run_end": "2027.01.02 00:00",
    "point": "45", "core_competency": '{"창의력": 22.5, "융합능력": 0}', "summary": "요약", "detail_text": "",
}


class ProgramImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "programs.csv"

    def load(self, *changes):
        """changes마다 ROW를 바꾼 행 하나씩으로 CSV를 만들어 읽고 검증한다."""
        with open(self.path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(ROW))
            writer.writeheader()
            writer.writerows({**ROW, **c} for c in changes)
        importer = ProgramImporter(HsportalCsvProgramSource(self.path))
        records = importer.load()
        importer.validate(records)
        return records

    def test_values(self):
        record = self.load({})[0]
        self.assertEqual((record.id, record.point), (100, 45))
        self.assertEqual(record.apply_start, datetime(2026, 12, 27, 23, 0))   # KST → UTC라 전날이 됨
        self.assertEqual(record.run_start, datetime(2026, 12, 31, 15, 0))
        self.assertEqual(record.competencies, (("창의력", Decimal("22.5")), ("융합능력", Decimal(0))))

    def test_blank_becomes_none(self):
        record = self.load({})[0]
        for column in ("department_sub", "place", "grade", "detail_text"):
            self.assertIsNone(getattr(record, column), column)

    def test_bad_value_names_program_and_column(self):
        for column, value in [("apply_end", "2026-12-29"), ("point", "많음"), ("title", ""),
                              ("core_competency", "{"), ("core_competency", '{"창의력": -1}')]:
            with self.subTest(column=column, value=value):
                with self.assertRaisesRegex(ValueError, f"100.*{column}"):
                    self.load({column: value})

    def test_duplicate_id(self):
        with self.assertRaisesRegex(ValueError, "중복"):
            self.load({}, {})

    def test_reversed_period(self):
        with self.assertRaisesRegex(ValueError, "apply_start"):
            self.load({"apply_end": "2026.12.01 00:00"})

    def test_too_long(self):
        with self.assertRaisesRegex(ValueError, "title"):
            self.load({"title": "가" * 201})


if __name__ == "__main__":
    unittest.main()
