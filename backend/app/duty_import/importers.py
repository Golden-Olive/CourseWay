"""직무(ncs_duties) 적재. 순서(load → validate → write)는 job_import의 BaseImporter를 따른다."""
from collections import Counter
from dataclasses import asdict

from app.job_import.importers import BaseImporter, _check_max_len, _check_unique

from .repositories import DutyRepository

# VARCHAR 길이 (db/schema.sql과 같아야 함)
DUTY_MAX = {"code": 10, "name": 100, "major_name": 50, "middle_name": 50, "minor_name": 50}


class DutyImporter(BaseImporter):
    label = "ncs_duties"

    def load(self):
        return self.source.duties()

    def validate(self, records):
        if not records:
            raise ValueError("NCS CSV에 세분류가 없음")
        _check_unique([r.code for r in records], "세분류코드")
        for attr, limit in DUTY_MAX.items():
            _check_max_len(records, attr, limit, f"직무 {attr}")

    def write(self, conn, records):
        DutyRepository(conn).upsert_many([asdict(r) for r in records])

    def summary(self, records):
        majors = Counter(r.major_name for r in records)
        return f"  대분류 {len(majors)}개, 세분류 {len(records)}개"
