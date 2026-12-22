"""적재 단위 레코드(DTO). 원천(CSV)과 DB 사이를 오가는 값만 담는다."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class ProgramRecord:
    """programs 한 행 + 그 프로그램의 program_competencies 행들. 시간은 UTC(tzinfo 없음)."""
    id: int
    status_filter: str
    title: str
    url: str
    department: str
    department_sub: str | None
    category: str
    category_sub: str | None
    contact_email: str | None
    contact_phone: str | None
    place: str | None
    target: str | None
    grade: str | None
    apply_start: datetime
    apply_end: datetime
    run_start: datetime
    run_end: datetime
    point: int
    summary: str | None
    detail_text: str | None
    competencies: tuple[tuple[str, Decimal], ...] = ()   # (역량명, 점수)
