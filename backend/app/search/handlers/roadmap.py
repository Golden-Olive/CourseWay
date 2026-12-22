"""직업 로드맵: 학년(학기) 추천 과목, 전체 로드맵 (DB)

- 로드맵(과목·학기)은 상상로드에서 세트를 골랐을 때만 만들어 저장됨 (검색은 로드맵을 만들지 않음: 느리고 AI 비용)
- 1위 세트 로드맵이 아직 없으면 → 추천 트랙 세트 + 이유로 답하고, 상상로드에서 로드맵을 만들라고 안내
"""
import logging

from ..models import SEMESTER_NAMES, Card, HandlerResult, Route, SearchQuery, SourceRef
from ..presenters.cards import course_line, semester_out
from ..sources import SearchSources
from .base import JobHandlerBase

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
            return self._roadmap.no_roadmap(job)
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
            return self.no_roadmap(job)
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

    # ------------------------------------------------------------------
    # 저장된 로드맵이 없을 때: 추천 트랙 세트(분석 때 저장됨) + 이유로 답함, 세트도 없으면 다음 단계로
    # ------------------------------------------------------------------
    def no_roadmap(self, job) -> HandlerResult | None:
        tracks = self._src.repo.job_tracks(job.code)
        if not tracks:
            logger.info("    [검색] %s: 저장된 로드맵·트랙 세트 없음 → 다음 단계로", job.name)
            return None
        get_reason = getattr(self._src.repo, "job_top_set_reason", None)
        reason = get_reason(job.code) if get_reason else ""
        logger.info("    [검색] %s: 저장된 로드맵 없음 → 추천 트랙 세트로 답함", job.name)
        facts = [f"직업: {job.name}", f"추천 트랙 세트(1위): {', '.join(tracks)}",
                 "로드맵(학기별 과목)은 아직 만들지 않음 (상상로드에서 트랙 세트를 고르면 만들어짐)"]
        if reason:
            facts.append(f"추천 이유: {reason}")
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            allowed_names={job.name, *tracks},
            sources=[SourceRef("db", f"{job.name} 추천 트랙 세트")],
            fallback_answer=(f"{job.name}에는 {' + '.join(tracks)} 세트를 가장 추천해요."
                             + (f" {reason}" if reason else "")
                             + " 학기별 로드맵은 상상로드에서 트랙 세트를 고르면 만들어져요."),
            follow_ups=[f"{job.name}에 필요한 직무", f"{tracks[0]} 과목 알려줘"],
            resolved={"job": job.name},
        )
