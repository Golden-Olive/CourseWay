"""학부·트랙 적재. 순서(load → validate → write)는 job_import의 BaseImporter를 따른다."""
from collections import Counter

from app.job_import.importers import BaseImporter, _check_max_len, _check_unique

from .repositories import DepartmentRepository, TrackRepository

# VARCHAR 길이 (db/schema.sql과 같아야 함)
TRACK_MAX = {"code": 10, "name": 50, "department": 50}


class TrackImporter(BaseImporter):
    label = "tracks"

    def load(self):
        return self.source.tracks()

    def validate(self, records):
        if not records:
            raise ValueError("CSV에 트랙이 없음")
        _check_unique([r.code for r in records], "트랙 코드")
        _check_unique([(r.department, r.name) for r in records], "학부 안의 트랙명")
        for attr, limit in TRACK_MAX.items():
            _check_max_len(records, attr, limit, f"트랙 {attr}")

    def write(self, conn, records):
        departments = DepartmentRepository(conn)
        departments.insert_missing(list(dict.fromkeys(r.department for r in records)))
        dept_ids = departments.ids_by_name()
        TrackRepository(conn).upsert_many([
            {"code": r.code, "department_id": dept_ids[r.department], "name": r.name, "kind": r.kind}
            for r in records])

    def summary(self, records):
        by_dept = Counter(r.department for r in records)
        lines = [f"  {d}: {n}개" for d, n in by_dept.items()]
        kinds = Counter(r.kind for r in records)
        lines.append(f"  합계: 학부 {len(by_dept)}, 트랙 {len(records)} "
                     f"({', '.join(f'{k} {n}' for k, n in kinds.items())})")
        return "\n".join(lines)
