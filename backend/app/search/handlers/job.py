"""직업: 하고 싶은 일 → 직업 찾기(LLM), 직업 정보 (DB)"""
import logging
from app.crag.interfaces import LLM
from app.repositories.search_repository import CourseDetail, CourseRow, DutyDetail, JobRow

from ..models import SEMESTER_NAMES, Card, HandlerResult, Route, SearchQuery, SourceRef
from ..presenters.cards import BADGE, CATEGORY_ORDER, course_line, course_out, semester_out, short
from ..sources import SearchSources
from .base import JobHandlerBase, ask_choice

logger = logging.getLogger(__name__)


# ======================================================================
# 하고 싶은 일 → 직업 (LLM이 DB 직업 목록 번호 중에서만 고름)
# ======================================================================
class JobFinderHandler:
    PROMPT = (
        "한성대학교 학생의 관심사에 맞는 직업을 아래 목록에서 최대 4개 고른다.\n"
        "- 반드시 목록 번호에서만 고를 것, 맞는 직업이 없으면 빈 목록\n"
        "- reason은 관심사와 이어지는 이유 한 문장 (목록에 있는 직무 이름 활용)\n\n"
        "관심사: {interest}\n\n목록 (번호. 직업 (분야): 직무):\n{jobs}\n\n"
        '형식: {{"picks": [{{"idx": 1, "reason": "이유"}}]}}'
    )
    MAX_PICKS = 4

    def __init__(self, sources: SearchSources, llm: LLM):
        self._src = sources
        self._llm = llm

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        jobs = list(self._src.names.jobs.values())
        if not jobs:
            return None
        duties = self._src.names.job_duties
        lines = [f"{i}. {j.name} ({j.field or '분야 없음'}): {', '.join(duties.get(j.code, [])[:4]) or '직무 정보 없음'}"
                 for i, j in enumerate(jobs, 1)]
        try:
            result = self._llm.chat_json(self.PROMPT.format(interest=query.interest or query.question, jobs="\n".join(lines)))
        except Exception as e:
            logger.warning("    [검색] 직업 찾기 LLM 실패 (%s)", e)
            return None
        picks, seen = [], set()
        for item in result.get("picks") or []:
            try:
                idx = int(item.get("idx"))
            except (TypeError, ValueError, AttributeError):
                continue
            if 1 <= idx <= len(jobs) and idx not in seen and len(picks) < self.MAX_PICKS:
                seen.add(idx)
                j = jobs[idx - 1]
                picks.append({"code": j.code, "name": j.name, "field": j.field or "",
                              "duties": duties.get(j.code, [])[:3], "reason": str(item.get("reason", ""))})
        if not picks:
            return None
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(f"{p['name']} ({p['field']}): {p['reason']}" for p in picks),
            cards=[Card("job_list", {"jobs": picks})],
            allowed_names={p["name"] for p in picks} | {d for p in picks for d in p["duties"]},
            sources=[SourceRef("db", "직업 목록")],
            fallback_answer=f"관심사에 맞는 직업을 찾았어요: {', '.join(p['name'] for p in picks)}",
            follow_ups=[f"{picks[0]['name']} 로드맵 보여줘"],
        )


# ======================================================================
# 직업 정보 (직업이 하는 일: 설명, 직무, 추천 트랙, 직업 관련 과목)
#   - 설명도 직무도 없으면 None → CRAG로 넘어감
# ======================================================================
class JobInfoHandler(JobHandlerBase):
    MAX_COURSES = 8

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        job, early = self._job(query, lambda n: f"{n}는 무슨 일을 해?")
        if job is None:
            return early
        duties = self._src.names.job_duties.get(job.code, [])
        if not duties and not job.description:
            logger.info("    [검색] %s: 설명·직무가 DB에 없음 → 다음 단계로", job.name)
            return None
        tracks = self._src.repo.job_tracks(job.code)
        related = [c.name for c in self._src.repo.job_roadmap(job.code) if c.job_related][: self.MAX_COURSES]
        facts = [
            f"직업: {job.name} (분야: {job.field or '정보 없음'})",
            f"설명: {job.description or '정보 없음'}",
            f"직무(NCS 세분류): {', '.join(duties) or '정보 없음'}",
            f"추천 트랙: {', '.join(tracks) or '정보 없음'}",
            f"직업 관련 과목: {', '.join(related) or '정보 없음'}",
        ]
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("job_info", {"code": job.code, "name": job.name, "field": job.field or "",
                                     "description": job.description or "", "duties": duties,
                                     "tracks": tracks, "courses": related})],
            allowed_names={job.name, *duties, *tracks, *related},
            sources=[SourceRef("db", f"{job.name} 직업 정보")],
            fallback_answer=(job.description or f"{job.name}의 직무: {', '.join(duties)}"),
            follow_ups=[f"{job.name} 로드맵 보여줘"] + ([f"{duties[0]} 직무는 뭐 배워?"] if duties else []),
            resolved={"job": job.name},
        )
