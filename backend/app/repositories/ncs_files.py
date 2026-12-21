"""NCS 파일 읽기 (input/ncs_*.csv) — 배치와 검색이 같이 씀
- 배치(base_data)와 검색(search)이 서로를 import하지 않도록 파일 읽기를 저장소 계층에 둠
"""
import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from app.helpers.config import DATA_DIR, NCS_JOB_TITLES_MAP_CSV

NCS_FILES = ("ncs_clpos_unit.csv", "ncs_ksa_ability_attitude.csv")


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_duty_units(input_dir: Path = DATA_DIR) -> dict[str, list[str]]:
    """직무(세분류 코드) → 능력단위 이름 목록 (순서 유지, 중복 없음)
    - DB에 넣지 않음 (ncs_duties.description은 '직무 설명' 칸이라 능력단위 목록을 넣지 않음, 능력단위 표는 아직 없음)"""
    units: dict[str, dict[str, None]] = {}
    for name in NCS_FILES:
        for r in read_csv(Path(input_dir) / name):
            code, unit = r["세분류코드"].strip(), (r.get("능력단위명") or "").strip()
            if code and unit:
                units.setdefault(code, {})[unit] = None
    return {code: list(names) for code, names in units.items()}


# ======================================================================
# 직업 → 필요한 직무 (input/ncs_job_titles_map.csv)
#   - 이 파일은 NCS 직책(원래직책명)마다 직업코드와 세분류(직무)를 이어 둔 표
#   - 한 직업에 같은 직무의 직책이 여러 개 묶여 있으면 그 직무가 그 직업의 대표 직무 → 직책 수가 많은 순서로 정렬
# ======================================================================
@dataclass(frozen=True)
class JobDutyRow:
    duty_code: str                 # NCS 세분류 코드 (ncs_duties.code)
    duty_name: str                 # NCS 세분류명
    title_count: int               # 이 직업으로 묶인 이 직무의 NCS 직책 수 (많을수록 대표 직무)
    levels: tuple[int, ...]        # 묶인 직책의 수준 (NCS 2~8, 작은 순서)


def load_job_duties(path: Path = NCS_JOB_TITLES_MAP_CSV) -> dict[str, list[JobDutyRow]]:
    """직업코드 → 필요한 직무 목록 (직책 수가 많은 순서, 같으면 세분류 코드 순서)"""
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    levels: dict[tuple[str, str], set[int]] = defaultdict(set)
    names: dict[str, str] = {}
    for r in read_csv(Path(path)):
        job, duty = r["직업코드"].strip(), r["세분류코드"].strip()
        if not job or not duty:
            continue
        counts[job][duty] += 1
        names[duty] = r["세분류명"].strip()
        if (r.get("직책수준") or "").strip().isdigit():
            levels[(job, duty)].add(int(r["직책수준"]))
    return {
        job: [JobDutyRow(d, names[d], n, tuple(sorted(levels[(job, d)])))
              for d, n in sorted(duties.items(), key=lambda kv: (-kv[1], kv[0]))]
        for job, duties in counts.items()
    }

