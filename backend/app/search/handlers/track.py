"""트랙 과목 (DB, 학기 빈 칸은 지식그래프)"""
import logging
from app.repositories.search_repository import CourseDetail, CourseRow, DutyDetail, JobRow

from ..models import SEMESTER_NAMES, Card, HandlerResult, Route, SearchQuery, SourceRef
from ..presenters.cards import BADGE, CATEGORY_ORDER, course_line, course_out, semester_out, short
from ..sources import SearchSources
from .base import JobHandlerBase, ask_choice

logger = logging.getLogger(__name__)


# ======================================================================
# 트랙 과목 (이수구분별로 묶은 카드)
# ======================================================================
class TrackCoursesHandler:
    def __init__(self, sources: SearchSources):
        self._src = sources

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        name, candidates = self._src.names.track_resolver.resolve(query.track)
        if not name:
            if candidates:
                return ask_choice("track", candidates, lambda n: f"{n} 과목 알려줘")
            return None
        rows = self._src.repo.track_courses(name)
        if not rows:
            return None
        # DB에 권장 학기가 없는 과목은 지식그래프(학년 + 개설 학기)로 채움
        missing = [c for c in rows if c.semester_no is None]
        filled = 0
        for c in missing:
            sems = self._src.graph.semesters([c.code])
            if sems:
                rows[rows.index(c)] = CourseRow(c.code, c.name, c.credits, sems[0], c.category, c.job_related)
                filled += 1
        if filled:
            logger.info("    [검색] 트랙 과목 %d개의 학기를 지식그래프에서 채움", filled)
        groups = []
        for cat in CATEGORY_ORDER + sorted({c.category or "" for c in rows} - set(CATEGORY_ORDER)):
            courses = [c for c in rows if (c.category or "") == cat]
            if courses:
                groups.append({"category": cat or "기타", "tag": BADGE.get(cat, ""), "courses": [
                    {**course_out(c), "semester": SEMESTER_NAMES[c.semester_no - 1] if c.semester_no else ""}
                    for c in courses]})
        facts = [f"트랙: {name}"] + [
            f"{g['category']}: " + ", ".join(f"{c['name']}({c['semester'] or '학기 정보 없음'})" for c in g["courses"])
            for g in groups]
        required = [c.name for c in rows if c.category == "전공필수"]
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("track_courses", {"track": name, "groups": groups})],
            allowed_names={name, *(c.name for c in rows)},
            sources=[SourceRef("db", f"{name} 교육과정")] + ([SourceRef("graph", "지식그래프: 과목 학년·개설 학기")] if filled else []),
            fallback_answer=f"{name} 과목은 {len(rows)}개예요."
                            + (f" 전공필수: {', '.join(required)}" if required else ""),
            follow_ups=[f"{name}에 맞는 직업은?"],
            resolved={"track": name},
        )
