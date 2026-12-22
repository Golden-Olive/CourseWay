"""직무 공통 능력 적재. 순서(load → validate → write)는 job_import의 BaseImporter를 따른다.

records 자리에는 목록 대신 CompetencyCatalog 하나가 오간다(len()은 요소 개수).
"""
from collections import Counter

from app.job_import.importers import BaseImporter, _check_max_len, _check_unique

from .records import CompetencyCatalog
from .repositories import AreaRepository, CompetencyRepository, ElementRepository

# VARCHAR/CHAR 길이 (db/schema.sql과 같아야 함)
AREA_MAX = {"code": 4, "name": 30}
COMPETENCY_MAX = {"code": 6, "name": 30, "description": 300}
ELEMENT_MAX = {"code": 20, "name": 30}


class CompetencyImporter(BaseImporter):
    label = "직무 공통 능력 요소"

    def load(self):
        return self.source.catalog()

    def validate(self, c: CompetencyCatalog):
        if not c.elements:
            raise ValueError("CSV에 직무 공통 능력이 없음")
        for items, limits, what in ((c.areas, AREA_MAX, "영역"),
                                    (c.competencies, COMPETENCY_MAX, "하위능력"),
                                    (c.elements, ELEMENT_MAX, "요소")):
            _check_unique([r.code for r in items], f"{what}코드")
            for attr, limit in limits.items():
                _check_max_len(items, attr, limit, f"{what} {attr}")
        _check_unique([r.name for r in c.areas], "영역명")
        _check_unique([r.name for r in c.competencies], "하위능력명")
        _check_unique([(r.competency_code, r.name) for r in c.elements], "하위능력 안의 요소명")

        wrong = [r.code for r in c.competencies if not r.code.startswith(r.area_code)]
        if wrong:
            raise ValueError(f"영역코드로 시작하지 않는 하위능력코드: {wrong[:10]}")
        wrong = [r.code for r in c.elements if not r.code.startswith(r.competency_code)]
        if wrong:
            raise ValueError(f"하위능력코드로 시작하지 않는 요소코드: {wrong[:10]}")

    def write(self, conn, c: CompetencyCatalog):
        areas = AreaRepository(conn)
        areas.upsert_many([{"code": r.code, "name": r.name} for r in c.areas])
        area_ids = areas.ids_by_code()

        competencies = CompetencyRepository(conn)
        competencies.upsert_many([
            {"code": r.code, "area_id": area_ids[r.area_code], "name": r.name, "description": r.description}
            for r in c.competencies])
        competency_ids = competencies.ids_by_code()

        ElementRepository(conn).upsert_many([
            {"code": r.code, "competency_id": competency_ids[r.competency_code], "name": r.name}
            for r in c.elements])

    def summary(self, c: CompetencyCatalog):
        comp_count = Counter(r.area_code for r in c.competencies)
        area_of = {r.code: r.area_code for r in c.competencies}
        elem_count = Counter(area_of[r.competency_code] for r in c.elements)
        lines = [f"  {a.code} {a.name}: 하위능력 {comp_count[a.code]}, 요소 {elem_count[a.code]}" for a in c.areas]
        lines.append(f"  합계: 영역 {len(c.areas)}, 하위능력 {len(c.competencies)}, 요소 {len(c.elements)}")
        return "\n".join(lines)
