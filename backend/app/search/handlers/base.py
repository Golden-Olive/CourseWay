"""Handler 공통
- Handler (Strategy 인터페이스): handle(query) → HandlerResult, 못 찾으면 None (routing이 다음으로 넘김)
- ask_choice: 이름이 애매할 때 되묻기
- JobHandlerBase (Template Method): 직업이 필요한 Handler의 공통 단계(직업 이름 확정·되묻기)
"""
import logging
from collections.abc import Callable
from typing import Protocol

from app.repositories.search_repository import JobRow

from ..models import Card, HandlerResult, Route, SearchQuery
from ..sources import SearchSources

logger = logging.getLogger(__name__)

# 직업을 되물을 때 보여 줄 예시 직업 (로드맵이 저장된 직업이 없을 때)
PREFERRED_JOBS = ("SW 개발자", "인공지능 개발자", "데이터 엔지니어", "IT 전략·컨설팅 전문가", "로봇 개발자")


class Handler(Protocol):
    def handle(self, query: SearchQuery) -> HandlerResult | None: ...


# ======================================================================
# 이름 확정이 안 될 때 되묻기
# ======================================================================
def ask_choice(kind: str, candidates: list[str], question_for: Callable[[str], str]) -> HandlerResult:
    label = {"job": "직업", "track": "트랙", "course": "과목", "duty": "직무"}[kind]
    return HandlerResult(
        route=Route.DB,
        cards=[Card("choice", {"kind": kind, "options": candidates})],
        fixed_answer=f"어떤 {label}을 말하는지 정확히 찾지 못했어요. 혹시 아래 중에 있나요?",
        follow_ups=[question_for(c) for c in candidates],
    )


class JobHandlerBase:
    """직업이 필요한 Handler 공통: 직업 이름 확정"""

    def __init__(self, sources: SearchSources):
        self._src = sources

    def example_jobs(self, n: int = 3) -> list[str]:
        """예시 직업: 로드맵이 저장된 직업(바로 답할 수 있음) → 자주 찾는 직업 → 나머지 순"""
        names = self._src.names.jobs
        get = getattr(self._src.repo, "jobs_with_roadmap", None)
        picks = [j for j in (get(n) if get else []) if j in names]
        picks += [j for j in PREFERRED_JOBS if j in names and j not in picks]
        picks += [j for j in names if j not in picks]
        return picks[:n]

    def _job(self, query: SearchQuery, question_for: Callable[[str], str]) -> tuple[JobRow | None, HandlerResult | None]:
        if not query.job:
            examples = self.example_jobs(3)
            return None, HandlerResult(
                route=Route.DB,
                fixed_answer="어떤 직업을 목표로 하는지 알려 주시면 그 직업 기준으로 찾아 드릴게요.",
                follow_ups=[question_for(n) for n in examples],
            )
        name, candidates = self._src.names.job_resolver.resolve(query.job)
        if name:
            return self._src.names.jobs[name], None
        if candidates:
            return None, ask_choice("job", candidates, question_for)
        logger.info("    [검색] DB에 없는 직업: %s → 지식그래프·웹으로", query.job)
        return None, None
