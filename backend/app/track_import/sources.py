"""학부·트랙 CSV를 TrackRecord 목록으로 바꾼다.

열: group, name, kind, track_code, note
- group은 학부(또는 교양·외부/학점인정·미분류 묶음) 이름 → departments.name
- kind 원문은 DB CHECK(트랙/학과/기타)에 맞게 바꾼다: 구분(교양·외부)·연계전공은 기타
"""
from app.graph.io_utils import iter_csv
from app.helpers.config import DEPTS_TRACKS_CSV

from .records import TrackRecord

KIND_MAP = {"트랙": "트랙", "학과": "학과", "구분": "기타", "연계전공": "기타"}
REQUIRED = ("group", "name", "kind", "track_code")


class DeptsTracksCsvSource:
    def __init__(self, csv_path=DEPTS_TRACKS_CSV):
        self.csv_path = csv_path

    def tracks(self) -> list[TrackRecord]:
        records = []
        for line, row in enumerate(iter_csv(self.csv_path), start=2):   # 1행은 헤더
            missing = [c for c in REQUIRED if c not in row]
            if missing:
                raise ValueError(f"{self.csv_path}에 없는 컬럼: {missing}")
            v = {c: (row[c] or "").strip() for c in REQUIRED}
            empty = [c for c in REQUIRED if not v[c]]
            if empty:
                raise ValueError(f"{line}행: 빈 값 {empty}")
            if v["kind"] not in KIND_MAP:
                raise ValueError(f"{line}행: 모르는 kind {v['kind']!r} (가능: {', '.join(KIND_MAP)})")
            records.append(TrackRecord(code=v["track_code"], name=v["name"], kind=KIND_MAP[v["kind"]],
                                       department=v["group"], source_kind=v["kind"]))
        return records
