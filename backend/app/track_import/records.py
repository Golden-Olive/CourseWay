"""적재 단위 레코드(DTO). CSV 한 행이 트랙 하나다."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TrackRecord:
    """tracks 한 행. department는 CSV의 group(학부 이름)이고 DB에 넣기 전에 department_id로 바꾼다."""
    code: str
    name: str
    kind: str          # 트랙 / 학과 / 기타 (DB 값)
    department: str
    source_kind: str   # CSV의 kind 원문 (트랙, 학과, 구분, 연계전공)
