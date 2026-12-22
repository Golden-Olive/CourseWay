"""학부·트랙 적재(app.track_import)의 CSV 읽기·검증·쓰기 테스트 (DB 없이, 임시 CSV와 가짜 저장소로)

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_track_import -v
"""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.helpers.config import DEPTS_TRACKS_CSV
from app.track_import import importers
from app.track_import.importers import TrackImporter
from app.track_import.sources import DeptsTracksCsvSource

HEADER = ["group", "name", "kind", "track_code", "note"]
ROWS = [
    ["컴퓨터공학부", "웹공학트랙", "트랙", "V024", ""],
    ["창의융합대학", "AI응용학과", "학과", "Y030", ""],
    ["교양", "교양필수", "구분", "L11E", "학부 아님"],
    ["미분류", "SW연계전공", "연계전공", "Y060", "소속 확인 필요"],
]


class TrackImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "tracks.csv"

    def importer(self, rows=ROWS, header=HEADER):
        with open(self.path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        return TrackImporter(DeptsTracksCsvSource(self.path))

    def load(self, rows=ROWS, header=HEADER):
        importer = self.importer(rows, header)
        records = importer.load()
        importer.validate(records)
        return records

    def test_kind_mapping(self):
        records = self.load()
        self.assertEqual([(r.code, r.kind, r.department) for r in records], [
            ("V024", "트랙", "컴퓨터공학부"), ("Y030", "학과", "창의융합대학"),
            ("L11E", "기타", "교양"), ("Y060", "기타", "미분류")])

    def test_real_file(self):
        importer = TrackImporter(DeptsTracksCsvSource(DEPTS_TRACKS_CSV))
        records = importer.load()
        importer.validate(records)
        self.assertEqual(len(records), 26)
        self.assertEqual(len({r.department for r in records}), 9)

    def test_unknown_kind(self):
        rows = [list(r) for r in ROWS]
        rows[0][2] = "부전공"
        with self.assertRaisesRegex(ValueError, "2행: 모르는 kind"):
            self.load(rows)

    def test_blank_code(self):
        rows = [list(r) for r in ROWS]
        rows[1][3] = " "
        with self.assertRaisesRegex(ValueError, "3행: 빈 값.*track_code"):
            self.load(rows)

    def test_duplicate_code(self):
        rows = [list(r) for r in ROWS]
        rows[1][3] = "V024"
        with self.assertRaisesRegex(ValueError, "트랙 코드 중복"):
            self.load(rows)

    def test_missing_column(self):
        with self.assertRaisesRegex(ValueError, "없는 컬럼"):
            self.load([r[:3] for r in ROWS], HEADER[:3])

    def test_write_rows(self):
        importer = self.importer()
        records = importer.load()
        depts, tracks = mock.MagicMock(), mock.MagicMock()
        depts.ids_by_name.return_value = {"컴퓨터공학부": 1, "창의융합대학": 2, "교양": 3, "미분류": 4}
        with mock.patch.object(importers, "DepartmentRepository", return_value=depts), \
                mock.patch.object(importers, "TrackRepository", return_value=tracks):
            importer.write(conn=object(), records=records)
        depts.insert_missing.assert_called_once_with(["컴퓨터공학부", "창의융합대학", "교양", "미분류"])
        rows = tracks.upsert_many.call_args.args[0]
        self.assertEqual(rows[2], {"code": "L11E", "department_id": 3, "name": "교양필수", "kind": "기타"})


if __name__ == "__main__":
    unittest.main()
