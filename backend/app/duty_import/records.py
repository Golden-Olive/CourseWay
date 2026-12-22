"""적재 단위 레코드(DTO)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class DutyRecord:
    """ncs_duties 한 행 (NCS 세분류). description은 원천이 없어 다루지 않는다."""
    code: str
    name: str
    major_name: str | None
    middle_name: str | None
    minor_name: str | None
