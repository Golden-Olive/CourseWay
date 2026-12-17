"""Strategy: 직업 분야·직업 목록을 어디서 읽을지.

원천이 바뀌면(다른 파일, API 등) JobCatalogSource를 따르는 구현을 새로 만들면 되고
importer 쪽은 바꿀 필요가 없다.
"""
from collections import defaultdict
from typing import Protocol

from app.graph.io_utils import iter_csv
from app.helpers.config import NCS_CLPOS_CSV, NCS_JOB_TITLES_CSV, NCS_JOB_TITLES_MAP_CSV

from .records import JobFieldRecord, JobRecord

FIELD_CODE_LEN = 2   # 세분류코드(8자리) 앞 2자리 = 대분류코드


class JobCatalogSource(Protocol):
    def fields(self) -> list[JobFieldRecord]: ...
    def jobs(self) -> list[JobRecord]: ...


def _put(mapping, key, value, what):
    """dict에 넣되, 같은 키에 다른 값이 이미 있으면 중단한다(중복은 접고 충돌만 잡는다)."""
    old = mapping.setdefault(key, value)
    if old != value:
        raise ValueError(f"{what} 충돌: {key} → {old!r} / {value!r}")


class NcsCsvJobCatalogSource:
    """NCS CSV 세 개로 분야(대분류)와 직업을 만든다.

    - ncs_clpos_unit.csv     세분류코드 → 대분류명, 중분류명 (7,905행 → 세분류 668개로 접힘)
    - ncs_job_titles_map.csv 직업코드 → 세분류코드     (2,909행 → 직업 1,546개로 접힘)
    - ncs_job_titles.csv     직업코드, 직업명
    """

    def __init__(self, clpos_csv=NCS_CLPOS_CSV, map_csv=NCS_JOB_TITLES_MAP_CSV, titles_csv=NCS_JOB_TITLES_CSV):
        self.clpos_csv, self.map_csv, self.titles_csv = clpos_csv, map_csv, titles_csv
        self._fields = None
        self._jobs = None

    def fields(self):
        self._load()
        return self._fields

    def jobs(self):
        self._load()
        return self._jobs

    def _load(self):
        if self._fields is not None:
            return
        segment_field = {}                       # 세분류코드 → 대분류코드
        field_name = {}                          # 대분류코드 → 대분류명
        field_middles = defaultdict(dict)        # 대분류코드 → {중분류명: None} (순서 유지 집합)
        for r in iter_csv(self.clpos_csv):
            seg = r["세분류코드"].strip()
            fcode = seg[:FIELD_CODE_LEN]
            _put(segment_field, seg, fcode, "세분류→대분류")
            _put(field_name, fcode, r["대분류"].strip(), "대분류코드→대분류명")
            field_middles[fcode][r["중분류"].strip()] = None

        job_field = {}                           # 직업코드 → 대분류코드
        for r in iter_csv(self.map_csv):
            job = r["직업코드"].strip()
            if not job:
                continue
            seg = r["세분류코드"].strip()
            if seg not in segment_field:
                raise ValueError(f"세분류코드 {seg}가 {self.clpos_csv.name}에 없음 (직업 {job})")
            _put(job_field, job, segment_field[seg], "직업→대분류")

        titles = {}
        for r in iter_csv(self.titles_csv):
            code, name = r["직업코드"].strip(), r["직업명"].strip()
            if not code or not name:
                raise ValueError(f"{self.titles_csv.name}에 빈 직업코드/직업명: {r}")
            if code in titles:
                raise ValueError(f"직업코드 중복: {code}")
            if code not in job_field:
                raise ValueError(f"직업 {code}({name})의 분류를 {self.map_csv.name}에서 찾을 수 없음")
            titles[code] = name

        self._fields = [
            JobFieldRecord(slug=fcode, name=field_name[fcode], sort_order=i,
                           middle_names=tuple(field_middles[fcode]))
            for i, fcode in enumerate(sorted(field_name), 1)
        ]

        by_field = defaultdict(list)
        for code in sorted(titles):
            by_field[job_field[code]].append(code)
        self._jobs = [
            JobRecord(code=code, name=titles[code], slug=code.lower(), field_slug=fcode, sort_order=i)
            for fcode in sorted(by_field)
            for i, code in enumerate(by_field[fcode], 1)
        ]
