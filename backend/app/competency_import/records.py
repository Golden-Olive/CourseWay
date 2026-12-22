"""적재 단위 레코드(DTO). CSV 한 행(요소 하나)을 영역·하위능력·요소 3단계로 나눠 담는다."""
from dataclasses import dataclass


@dataclass(frozen=True)
class AreaRecord:
    """ncs_competency_areas 한 행 (영역)."""
    code: str
    name: str


@dataclass(frozen=True)
class CompetencyRecord:
    """ncs_competencies 한 행 (하위능력). area_code로 영역을 가리킨다."""
    code: str
    area_code: str
    name: str
    description: str


@dataclass(frozen=True)
class ElementRecord:
    """ncs_competency_elements 한 행 (요소). competency_code로 하위능력을 가리킨다."""
    code: str
    competency_code: str
    name: str


@dataclass(frozen=True)
class CompetencyCatalog:
    """CSV 전체를 3단계로 나눈 결과. 각 목록은 CSV에 처음 나온 순서를 따른다."""
    areas: tuple[AreaRecord, ...]
    competencies: tuple[CompetencyRecord, ...]
    elements: tuple[ElementRecord, ...]

    def __len__(self):
        """BaseImporter가 len(records)로 적재 개수를 적으므로 요소 개수를 돌려준다."""
        return len(self.elements)
