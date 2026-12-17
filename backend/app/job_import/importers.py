"""Template Method: 적재 순서(load → validate → write)는 BaseImporter가 정하고,
각 단계의 내용은 하위 클래스가 채운다."""
from abc import ABC, abstractmethod
from collections import Counter

from .describers import FieldDescriber
from .repositories import JobFieldRepository, JobRepository
from .sources import JobCatalogSource


class BaseImporter(ABC):
    label = ""

    def __init__(self, source: JobCatalogSource):
        self.source = source

    def run(self, conn=None, dry_run=False) -> str:
        """conn이 없거나 dry_run이면 읽기·검증만 하고 DB에 쓰지 않는다."""
        records = self.load()
        self.validate(records)
        if dry_run or conn is None:
            return f"[dry-run] {self.label} {len(records)}개 (DB에 쓰지 않음)\n{self.summary(records)}"
        self.write(conn, records)
        return f"{self.label} {len(records)}개 적재\n{self.summary(records)}"

    @abstractmethod
    def load(self) -> list: ...

    @abstractmethod
    def validate(self, records: list) -> None: ...

    @abstractmethod
    def write(self, conn, records: list) -> None: ...

    def summary(self, records: list) -> str:
        return ""


def _check_unique(values, what):
    dup = [v for v, n in Counter(values).items() if n > 1]
    if dup:
        raise ValueError(f"{what} 중복: {dup[:10]}")


def _check_max_len(records, attr, limit, what):
    over = [getattr(r, attr) for r in records if getattr(r, attr) and len(getattr(r, attr)) > limit]
    if over:
        raise ValueError(f"{what}이(가) {limit}자를 넘음: {over[:5]}")


class JobFieldImporter(BaseImporter):
    label = "job_fields"

    def __init__(self, source, describer_factory):
        """describer_factory(conn) -> FieldDescriber. DB에서 기존 설명을 읽어야 해서 conn을 받아 만든다."""
        super().__init__(source)
        self.describer_factory = describer_factory
        self.describer: FieldDescriber | None = None

    def load(self):
        return self.source.fields()

    def validate(self, records):
        _check_unique([r.slug for r in records], "분야 slug")
        _check_max_len(records, "slug", 30, "분야 slug")
        _check_max_len(records, "name", 50, "분야명")

    def write(self, conn, records):
        self.describer = self.describer_factory(conn)
        descriptions = self.describer.describe(records)
        JobFieldRepository(conn).upsert_many([r.with_description(descriptions.get(r.slug)) for r in records])

    def summary(self, records):
        lines = [f"  {r.slug} {r.name} (중분류 {len(r.middle_names)}개)" for r in records]
        reused = getattr(self.describer, "reused", None)
        if reused is not None:
            lines.append(f"  분야 설명 재사용 {reused}, 생성 {self.describer.generated}")
        return "\n".join(lines)


class JobImporter(BaseImporter):
    label = "jobs"

    def load(self):
        return self.source.jobs()

    def validate(self, records):
        _check_unique([r.code for r in records], "직업코드")
        _check_unique([r.slug for r in records], "직업 slug")
        _check_max_len(records, "code", 20, "직업코드")
        _check_max_len(records, "slug", 30, "직업 slug")
        _check_max_len(records, "name", 50, "직업명")
        known = {f.slug for f in self.source.fields()}
        unknown = sorted({r.field_slug for r in records} - known)
        if unknown:
            raise ValueError(f"분야 목록에 없는 field_slug: {unknown}")

    def write(self, conn, records):
        field_ids = JobFieldRepository(conn).ids_by_slug()
        missing = sorted({r.field_slug for r in records} - set(field_ids))
        if missing:
            raise ValueError(f"DB job_fields에 없는 분야: {missing} (분야를 먼저 적재해야 함)")
        JobRepository(conn).upsert_many([
            {"code": r.code, "field_id": field_ids[r.field_slug], "slug": r.slug, "name": r.name,
             "description": r.description, "sort_order": r.sort_order}
            for r in records])

    def summary(self, records):
        names = {f.slug: f.name for f in self.source.fields()}
        counts = Counter(r.field_slug for r in records)
        return "\n".join(f"  {slug} {names[slug]}: {counts[slug]}" for slug in sorted(counts))
