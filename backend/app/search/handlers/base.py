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

    def _job(self, query: SearchQuery, question_for: Callable[[str], str]) -> tuple[JobRow | None, HandlerResult | None]:
        if not query.job:
            examples = list(self._src.names.jobs)[:3]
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
