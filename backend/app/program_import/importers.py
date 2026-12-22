"""비교과 프로그램 적재. 순서(load → validate → write)는 job_import의 BaseImporter를 따른다."""
from collections import Counter

from app.job_import.importers import BaseImporter, _check_max_len, _check_unique

from .repositories import ProgramCompetencyRepository, ProgramRepository

# programs의 VARCHAR 길이 (db/schema.sql과 같아야 함)
MAX_LENGTHS = {
    "status_filter": 30, "title": 200, "url": 255, "department": 100, "department_sub": 100,
    "category": 50, "category_sub": 50, "contact_email": 255, "contact_phone": 50,
    "place": 200, "target": 200, "grade": 100,
}


class ProgramImporter(BaseImporter):
    label = "programs"

    def load(self):
        return self.source.programs()

    def validate(self, records):
        if not records:
            raise ValueError("CSV에 프로그램이 없음")
        _check_unique([r.id for r in records], "프로그램 id")
        for column, limit in MAX_LENGTHS.items():
            _check_max_len(records, column, limit, column)
        for start, end in (("apply_start", "apply_end"), ("run_start", "run_end")):
            wrong = [r.id for r in records if getattr(r, start) > getattr(r, end)]
            if wrong:
                raise ValueError(f"{start}가 {end}보다 늦은 프로그램: {wrong[:10]}")

    def write(self, conn, records):
        ProgramRepository(conn).upsert_many(records)
        ProgramCompetencyRepository(conn).replace_many(records)

    def summary(self, records):
        counts = Counter(r.category for r in records)
        lines = [f"  {category}: {n}" for category, n in counts.most_common()]
        lines.append(f"  핵심역량 점수 {sum(len(r.competencies) for r in records)}개")
        return "\n".join(lines)
