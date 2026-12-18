"""NCS 파일 읽기 (input/ncs_*.csv) — 배치와 검색이 같이 씀
- 배치(base_data)와 검색(search)이 서로를 import하지 않도록 파일 읽기를 저장소 계층에 둠
"""
import csv
from pathlib import Path

from app.helpers.config import DATA_DIR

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
