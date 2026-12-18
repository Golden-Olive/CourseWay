"""DB 이름 목록 (직업·트랙·과목·직무) + 이름 맞추기
- DB에서 한 번만 읽어 둠 (서버를 다시 켜면 새로 읽음)
"""
from functools import cached_property

from app.repositories.search_repository import JobRow, SearchRepository

from ..understand.resolver import NameResolver


class NameDirectory:
    def __init__(self, repo: SearchRepository):
        self.repo = repo

    @cached_property
    def jobs(self) -> dict[str, JobRow]:
        return {j.name: j for j in self.repo.list_jobs()}

    @cached_property
    def job_duties(self) -> dict[str, list[str]]:
        return self.repo.job_duty_map()

    @cached_property
    def job_resolver(self) -> NameResolver:
        return NameResolver(list(self.jobs))

    @cached_property
    def track_resolver(self) -> NameResolver:
        return NameResolver(self.repo.list_track_names())

    @cached_property
    def course_resolver(self) -> NameResolver:
        return NameResolver(self.repo.list_course_names())

    @cached_property
    def course_names(self) -> set[str]:
        return set(self.course_resolver.names)

    @cached_property
    def duty_resolver(self) -> NameResolver:
        return NameResolver(self.repo.list_duty_names())

    @cached_property
    def duty_units(self) -> dict[str, list[str]]:
        """직무 코드 → 능력단위 이름 (NCS 파일에서 바로 읽음, DB에 능력단위 표가 없어서)"""
        try:
            from app.batch.base_data import load_duty_units
            return load_duty_units()
        except Exception as e:
            logger.warning("    [검색] NCS 능력단위 파일을 못 읽음 → 지식그래프만 사용 (%s)", e)
            return {}
