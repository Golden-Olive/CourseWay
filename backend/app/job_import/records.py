"""적재 단위 레코드(DTO). 원천(CSV)과 DB 사이를 오가는 값만 담는다."""
from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class JobFieldRecord:
    """job_fields 한 행. slug는 NCS 대분류코드 2자리."""
    slug: str
    name: str
    sort_order: int
    description: str | None = None
    # LLM 설명 생성에 쓰는 근거(소속 중분류명). DB에는 넣지 않는다.
    middle_names: tuple[str, ...] = field(default=(), compare=False)

    def with_description(self, description):
        return replace(self, description=description)


@dataclass(frozen=True)
class JobRecord:
    """jobs 한 행. field_slug는 DB에 넣기 전에 field_id로 바꾼다."""
    code: str
    name: str
    slug: str
    field_slug: str
    sort_order: int
    description: str | None = None
