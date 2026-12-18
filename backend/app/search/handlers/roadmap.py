"""직업 로드맵: 학년(학기) 추천 과목, 전체 로드맵 (DB)"""
import logging
from app.repositories.search_repository import CourseDetail, CourseRow, DutyDetail, JobRow

from ..models import SEMESTER_NAMES, Card, HandlerResult, Route, SearchQuery, SourceRef
from ..presenters.cards import BADGE, CATEGORY_ORDER, course_line, course_out, semester_out, short
from ..sources import SearchSources
from .base import JobHandlerBase, ask_choice

logger = logging.getLogger(__name__)


# ======================================================================
# 직업 + 학년(학기) 추천 과목 (그림의 "2학년 추천 과목" 카드)
#   - 학년이 없으면 전체 로드맵으로 처리
# ======================================================================
class SemesterCoursesHandler(JobHandlerBase):
    def __init__(self, sources: SearchSources, roadmap: "RoadmapHandler"):
        super().__init__(sources)
        self._roadmap = roadmap

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        if query.year is None:
            return self._roadmap.handle(query)
        year, term = query.year, query.term
        job, early = self._job(query, lambda n: f"{n} {year}학년 때 들을 과목")
        if job is None:
            return early
        rows = self._src.repo.job_roadmap(job.code)
        if not rows:
            logger.info("    [검색] %s: 저장된 로드맵 없음 → 다음 단계로", job.name)
            return None
        nos = [(year - 1) * 2 + term] if term else [(year - 1) * 2 + 1, (year - 1) * 2 + 2]
        semesters = [semester_out(no, rows) for no in nos]
        tracks = self._src.repo.job_tracks(job.code)
        title = f"{year}-{term} 추천 과목" if term else f"{year}학년 추천 과목"
        picked = [c for c in rows if c.semester_no in nos]

        facts = [f"직업: {job.name}", f"추천 트랙: {', '.join(tracks) or '없음'}"]
        for no in nos:
            names = [course_line(c) for c in rows if c.semester_no == no]
            facts.append(f"{SEMESTER_NAMES[no - 1]}: {', '.join(names) or '과목 없음'}")
        period = title.replace(" 추천 과목", "")
        fallback = (f"{job.name} 기본 로드맵의 {period} 과목이에요." if picked
                    else f"{job.name} 기본 로드맵에는 {period}에 들어간 과목이 없어요.")
        if tracks:
            fallback += f" 추천 트랙: {', '.join(tracks)}"
        follow = ([f"{year + 1}학년은요?"] if year < 4 else []) + [f"{job.name} 전체 로드맵 보여줘"]
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("semester_courses", {"title": title, "job": {"code": job.code, "name": job.name},
                                             "tracks": tracks, "semesters": semesters})],
            allowed_names={job.name, *tracks, *(c.name for c in picked)},
            sources=[SourceRef("db", f"{job.name} 기본 로드맵")],
            fallback_answer=fallback,
            follow_ups=follow,
            resolved={"job": job.name, "year": year, "term": term},
        )


# ======================================================================
# 직업 전체 로드맵 (8학기 요약 카드)
# ======================================================================
class RoadmapHandler(JobHandlerBase):
    def handle(self, query: SearchQuery) -> HandlerResult | None:
        job, early = self._job(query, lambda n: f"{n} 로드맵 보여줘")
        if job is None:
            return early
        rows = self._src.repo.job_roadmap(job.code)
        if not rows:
            logger.info("    [검색] %s: 저장된 로드맵 없음 → 다음 단계로", job.name)
            return None
        tracks = self._src.repo.job_tracks(job.code)
        semesters = [semester_out(no, rows) for no in range(1, 9)]
        total = sum(c.credits or 0 for c in rows)
        facts = [f"직업: {job.name}", f"추천 트랙: {', '.join(tracks) or '없음'}", f"총 {total}학점, {len(rows)}과목"]
        facts += [f"{s['term']}: {', '.join(course_line(c) for c in rows if c.semester_no == no) or '과목 없음'}"
                  for no, s in enumerate(semesters, 1)]
        related = [c.name for c in rows if c.job_related]
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("roadmap", {"job": {"code": job.code, "name": job.name}, "tracks": tracks,
                                    "total_credits": total, "semesters": semesters})],
            allowed_names={job.name, *tracks, *(c.name for c in rows)},
            sources=[SourceRef("db", f"{job.name} 기본 로드맵")],
            fallback_answer=f"{job.name} 기본 로드맵은 총 {total}학점, {len(rows)}과목이에요."
                            + (f" 직업과 바로 이어지는 과목은 {', '.join(related[:3])} 등이에요." if related else ""),
            follow_ups=[f"{job.name} 1학년 때 들을 과목", f"{job.name} 4학년 때 들을 과목"],
            resolved={"job": job.name},
        )
