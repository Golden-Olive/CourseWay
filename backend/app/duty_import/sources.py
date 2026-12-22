"""NCS CSV들에서 세분류(직무) 목록을 만든다.

두 파일 모두 능력단위(요소) 하나가 한 행이라 세분류 값이 행마다 반복된다(ksa 파일은 100MB가 넘어 한 줄씩 읽는다).
같은 세분류코드인데 이름·분류명이 다르면 파일·행 번호를 알려 주고 중단한다.
"""
from app.graph.io_utils import iter_csv
from app.helpers.config import NCS_CLPOS_CSV, NCS_KSA_CSV

from .records import DutyRecord

COLUMNS = ("세분류코드", "세분류명", "대분류", "중분류", "소분류")


class NcsDutyCsvSource:
    def __init__(self, csv_paths=(NCS_CLPOS_CSV, NCS_KSA_CSV)):
        self.csv_paths = tuple(csv_paths)

    def duties(self) -> list[DutyRecord]:
        seen: dict[str, tuple[DutyRecord, str]] = {}   # 코드 → (레코드, 처음 나온 위치)
        for path in self.csv_paths:
            for line, row in enumerate(iter_csv(path), start=2):   # 1행은 헤더
                if line == 2:
                    missing = [c for c in COLUMNS if c not in row]
                    if missing:
                        raise ValueError(f"{path}에 없는 컬럼: {missing}")
                v = {c: (row[c] or "").strip() for c in COLUMNS}
                if not v["세분류코드"]:
                    continue
                if not v["세분류명"]:
                    raise ValueError(f"{path.name} {line}행: 세분류명이 비어 있음 ({v['세분류코드']})")
                record = DutyRecord(code=v["세분류코드"], name=v["세분류명"],
                                    major_name=v["대분류"] or None, middle_name=v["중분류"] or None,
                                    minor_name=v["소분류"] or None)
                old = seen.get(record.code)
                if old is None:
                    seen[record.code] = (record, f"{path.name} {line}행")
                elif old[0] != record:
                    raise ValueError(f"{path.name} {line}행: 세분류 {record.code}의 값이 {old[1]}과 다름 "
                                     f"({old[0]} ≠ {record})")
        return [r for r, _ in seen.values()]
