"""비교과 포털 CSV를 ProgramRecord로 바꾼다. 값이 잘못되면 프로그램 id와 컬럼명을 알려 주고 중단한다."""
import json
from datetime import datetime, timedelta
from decimal import Decimal

from app.graph.io_utils import iter_csv
from app.helpers.config import HSPORTAL_PROGRAMS_CSV

from .records import ProgramRecord

DATETIME_FORMAT = "%Y.%m.%d %H:%M"
KST_OFFSET = timedelta(hours=9)   # CSV는 한국 시간, DB는 UTC

REQUIRED_TEXT = ("status_filter", "title", "url", "department", "category")
OPTIONAL_TEXT = ("department_sub", "category_sub", "contact_email", "contact_phone",
                 "place", "target", "grade", "summary", "detail_text")
DATETIMES = ("apply_start", "apply_end", "run_start", "run_end")
COLUMNS = ("id", *REQUIRED_TEXT, *OPTIONAL_TEXT, *DATETIMES, "point", "core_competency")


def _required(value):
    if not value:
        raise ValueError("빈 값")
    return value


def _non_negative_int(value):
    number = int(value)
    if number < 0:
        raise ValueError("음수")
    return number


def _kst_to_utc(value):
    return datetime.strptime(value, DATETIME_FORMAT) - KST_OFFSET


def _competencies(value):
    if not value:
        return ()
    data = json.loads(value, parse_float=Decimal)
    if not isinstance(data, dict):
        raise ValueError("JSON 객체가 아님")
    result = []
    for name, score in data.items():
        if isinstance(score, bool) or not isinstance(score, (int, Decimal)) or score < 0:
            raise ValueError(f"{name} 점수가 0 이상의 숫자가 아님: {score!r}")
        result.append((_required(name.strip()), Decimal(score)))
    return tuple(result)


def _parse_row(row):
    def read(column, convert):
        value = (row[column] or "").strip()
        try:
            return convert(value)
        except ValueError as e:
            raise ValueError(f"프로그램 {row['id']}의 {column} 값이 잘못됨: {value[:50]!r} ({e})") from e

    values = {"id": read("id", _non_negative_int), "point": read("point", _non_negative_int)}
    values.update({c: read(c, _required) for c in REQUIRED_TEXT})
    values.update({c: read(c, lambda v: v or None) for c in OPTIONAL_TEXT})
    values.update({c: read(c, _kst_to_utc) for c in DATETIMES})
    return ProgramRecord(**values, competencies=read("core_competency", _competencies))


class HsportalCsvProgramSource:
    def __init__(self, csv_path=HSPORTAL_PROGRAMS_CSV):
        self.csv_path = csv_path

    def programs(self) -> list[ProgramRecord]:
        records = []
        for row in iter_csv(self.csv_path):
            missing = [c for c in COLUMNS if c not in row]
            if missing:
                raise ValueError(f"{self.csv_path}에 없는 컬럼: {missing}")
            records.append(_parse_row(row))
        return records
