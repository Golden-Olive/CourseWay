"""직무 적재(app.duty_import)의 CSV 읽기·검증 테스트 (DB 없이, 임시 CSV로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_duty_import -v
"""
import csv
import tempfile
import unittest
from pathlib import Path

from app.duty_import.importers import DutyImporter
from app.duty_import.sources import NcsDutyCsvSource

HEADER = ["대분류", "중분류", "소분류", "세분류코드", "세분류명", "능력단위코드", "능력단위명"]
CLPOS = [
    ["정보통신", "정보기술", "정보기술개발", "20010202", "응용SW엔지니어링", "2001020201_16v4", "요구사항 확인"],
    ["정보통신", "정보기술", "정보기술개발", "20010202", "응용SW엔지니어링", "2001020202_16v4", "화면 설계"],
    ["건설", "건설공사관리", "건설시공전관리", "14010101", "설계기획관리", "1401010108_14v1", "VE 수행계획수립"],
]
KSA = [
    ["정보통신", "정보기술", "정보기술개발", "20010202", "응용SW엔지니어링", "2001020201_16v4", "요구사항 확인"],
    ["정보통신", "정보기술", "정보기술운영", "20010301", "IT시스템관리", "2001030101_16v3", "IT시스템 운영기획"],
]


class DutyImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write_csv(self, name, rows, header=HEADER):
        path = self.dir / name
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        return path

    def load(self, clpos=CLPOS, ksa=KSA, header=HEADER):
        importer = DutyImporter(NcsDutyCsvSource([self.write_csv("clpos.csv", clpos, header),
                                                  self.write_csv("ksa.csv", ksa, header)]))
        records = importer.load()
        importer.validate(records)
        return records

    def test_union_of_files(self):
        records = self.load()
        self.assertEqual([(r.code, r.name, r.major_name, r.minor_name) for r in records], [
            ("20010202", "응용SW엔지니어링", "정보통신", "정보기술개발"),
            ("14010101", "설계기획관리", "건설", "건설시공전관리"),
            ("20010301", "IT시스템관리", "정보통신", "정보기술운영")])

    def test_conflict_between_files(self):
        ksa = [list(r) for r in KSA]
        ksa[0][4] = "다른 이름"
        with self.assertRaisesRegex(ValueError, "ksa.csv 2행: 세분류 20010202.*clpos.csv 2행"):
            self.load(ksa=ksa)

    def test_blank_name(self):
        clpos = [list(r) for r in CLPOS]
        clpos[2][4] = ""
        with self.assertRaisesRegex(ValueError, "clpos.csv 4행: 세분류명이 비어 있음"):
            self.load(clpos=clpos)

    def test_missing_column(self):
        with self.assertRaisesRegex(ValueError, "없는 컬럼"):
            self.load([r[1:] for r in CLPOS], [r[1:] for r in KSA], HEADER[1:])

    def test_too_long(self):
        clpos = [list(r) for r in CLPOS]
        clpos[2][4] = "가" * 101
        with self.assertRaisesRegex(ValueError, "name"):
            self.load(clpos=clpos)


if __name__ == "__main__":
    unittest.main()
