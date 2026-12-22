"""직무 공통 능력 적재(app.competency_import)의 CSV 읽기·검증 테스트 (DB 없이, 임시 CSV로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_competency_import -v
"""
import csv
import tempfile
import unittest
from pathlib import Path

from app.competency_import.importers import CompetencyImporter
from app.competency_import.sources import NcsCommonCompetencyCsvSource
from app.helpers.config import NCS_COMMON_COMPETENCY_CSV

HEADER = ["영역코드", "영역명", "하위능력코드", "하위능력명", "하위능력설명", "요소코드", "요소명"]
ROWS = [
    ["0001", "의사소통능력", "000101", "문서소통능력", "문서를 이해하는 능력", "00010101_26v1", "문서이해능력"],
    ["0001", "의사소통능력", "000101", "문서소통능력", "문서를 이해하는 능력", "00010102_26v1", "문서작성능력"],
    ["0001", "의사소통능력", "000102", "구두소통능력", "말로 소통하는 능력", "00010201_26v1", "경청능력"],
    ["0002", "수리능력", "000201", "연산능력", "계산하는 능력", "00020101_26v1", "기초연산능력"],
]


class CompetencyImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "competency.csv"

    def load(self, rows=ROWS, header=HEADER):
        with open(self.path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        importer = CompetencyImporter(NcsCommonCompetencyCsvSource(self.path))
        catalog = importer.load()
        importer.validate(catalog)
        return catalog

    def changed(self, index, value, row=0):
        rows = [list(r) for r in ROWS]
        rows[row][index] = value
        return rows

    def test_split_into_three_levels(self):
        c = self.load()
        self.assertEqual([a.code for a in c.areas], ["0001", "0002"])
        self.assertEqual([(x.code, x.area_code) for x in c.competencies],
                         [("000101", "0001"), ("000102", "0001"), ("000201", "0002")])
        self.assertEqual(len(c), 4)
        self.assertEqual(c.elements[2].competency_code, "000102")

    def test_real_file(self):
        importer = CompetencyImporter(NcsCommonCompetencyCsvSource(NCS_COMMON_COMPETENCY_CSV))
        c = importer.load()
        importer.validate(c)
        self.assertEqual((len(c.areas), len(c.competencies), len(c.elements)), (7, 21, 63))

    def test_inconsistent_repeated_values(self):
        for index, what in [(1, "영역"), (4, "하위능력")]:
            with self.subTest(what=what):
                with self.assertRaisesRegex(ValueError, f"3행: {what}"):
                    self.load(self.changed(index, "다른 값", row=1))

    def test_blank_value(self):
        with self.assertRaisesRegex(ValueError, "2행: 빈 값.*요소명"):
            self.load(self.changed(6, " "))

    def test_missing_column(self):
        with self.assertRaisesRegex(ValueError, "없는 컬럼"):
            self.load([r[:-1] for r in ROWS], HEADER[:-1])

    def test_code_prefix(self):
        with self.assertRaisesRegex(ValueError, "요소코드"):
            self.load(self.changed(5, "99990101_26v1"))
        rows = [list(r) for r in ROWS]
        rows[3][2] = "000901"
        with self.assertRaisesRegex(ValueError, "하위능력코드"):
            self.load(rows)

    def test_duplicate_name(self):
        rows = [list(r) for r in ROWS]
        rows[3][3] = "문서소통능력"
        with self.assertRaisesRegex(ValueError, "하위능력명 중복"):
            self.load(rows)

    def test_too_long(self):
        rows = [list(r) for r in ROWS]
        for r in rows[:2]:
            r[4] = "가" * 301
        with self.assertRaisesRegex(ValueError, "description"):
            self.load(rows)


if __name__ == "__main__":
    unittest.main()
