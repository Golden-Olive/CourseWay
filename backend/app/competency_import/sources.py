"""NCS 직무 공통 능력 CSV를 CompetencyCatalog로 바꾼다.

CSV는 요소 하나가 한 행이고, 영역·하위능력 값이 행마다 반복된다. 같은 코드인데 이름·설명이 다르면
행 번호와 코드를 알려 주고 중단한다.
"""
from app.graph.io_utils import iter_csv
from app.helpers.config import NCS_COMMON_COMPETENCY_CSV

from .records import AreaRecord, CompetencyCatalog, CompetencyRecord, ElementRecord

# CSV 컬럼명 → 레코드 필드
COLUMNS = {
    "영역코드": "area_code", "영역명": "area_name",
    "하위능력코드": "competency_code", "하위능력명": "competency_name", "하위능력설명": "description",
    "요소코드": "element_code", "요소명": "element_name",
}


def _add(seen: dict, record, line: int, what: str):
    """코드가 처음이면 넣고, 이미 있으면 내용이 같은지 확인한다."""
    old = seen.get(record.code)
    if old is None:
        seen[record.code] = record
    elif old != record:
        raise ValueError(f"{line}행: {what} {record.code}의 값이 앞 행과 다름 ({old} ≠ {record})")


class NcsCommonCompetencyCsvSource:
    def __init__(self, csv_path=NCS_COMMON_COMPETENCY_CSV):
        self.csv_path = csv_path

    def catalog(self) -> CompetencyCatalog:
        areas, competencies, elements = {}, {}, {}
        for line, row in enumerate(iter_csv(self.csv_path), start=2):   # 1행은 헤더
            missing = [c for c in COLUMNS if c not in row]
            if missing:
                raise ValueError(f"{self.csv_path}에 없는 컬럼: {missing}")
            v = {field: (row[column] or "").strip() for column, field in COLUMNS.items()}
            empty = [column for column, field in COLUMNS.items() if not v[field]]
            if empty:
                raise ValueError(f"{line}행: 빈 값 {empty}")
            _add(areas, AreaRecord(v["area_code"], v["area_name"]), line, "영역")
            _add(competencies, CompetencyRecord(v["competency_code"], v["area_code"],
                                                v["competency_name"], v["description"]), line, "하위능력")
            _add(elements, ElementRecord(v["element_code"], v["competency_code"], v["element_name"]), line, "요소")
        return CompetencyCatalog(tuple(areas.values()), tuple(competencies.values()), tuple(elements.values()))
