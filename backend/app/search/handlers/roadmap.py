"""직업 로드맵: 학년(학기) 추천 과목, 전체 로드맵 (DB)

- 로드맵(과목·학기)은 직업의 1위 트랙 세트 로드맵 (DB roadmaps job_rank 1)
- 1위 세트 로드맵이 아직 없으면 → "만드는 중" 카드로 답함 (roadmap_building)
  - 실제로 만드는 건 화면: 상상로드와 같은 API로 직업 분석 → 1위 세트 로드맵을 만들어 저장
  - 다 만들면 화면이 같은 질문을 다시 물음 → 그때는 저장된 로드맵으로 답함
"""
import logging

from ..models import SEMESTER_NAMES, Card, HandlerResult, Route, SearchQuery, SourceRef
from ..presenters.cards import BADGE
from ..presenters.cards import course_line, semester_out
from ..sources import SearchSources
from .base import JobHandlerBase

logger = logging.getLogger(__name__)


# ======================================================================
# 직업 + 학년(학기) 추천 과목 (그림의 "2학년 추천 과목" 카드)
#   - 학년이 없으면 전체 로드맵으로 처리
#   - 직업이 없으면 되묻지 않고 그 학기 일반 추천 (교육과정 기준, 학부별)
# ======================================================================
PICKS_PER_GROUP = 4          # 일반 추천: 학부마다 보여 줄 과목 수
UNKNOWN_DEPT = "기타"        # 학부를 모르는 교육과정 (departments.name이 미분류)


def pick_score(p) -> int:
    """일반 추천 점수: 뒤 과목이 많이 기다리는 과목 > 전공필수 > 여러 트랙 공통"""
    return p.unlocks * 2 + p.required * 2 + p.tracks


class SemesterCoursesHandler(JobHandlerBase):
    def __init__(self, sources: SearchSources, roadmap: "RoadmapHandler"):
        super().__init__(sources)
        self._roadmap = roadmap

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        if query.year is None:
            return self._roadmap.handle(query)
        year, term = query.year, query.term
        if not query.job:
            general = self._general(year, term)
            if general is not None:
                return general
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


    # ------------------------------------------------------------------
    # 직업 없이 학기 추천: 교육과정에서 그 학기에 권장된 전공 과목을 점수순으로, 학부마다 몇 개씩
    #   - 점수: 뒤 과목의 선수과목인 수 + 전공필수인 트랙 수 (각 2배) + 들어 있는 트랙 수
    #   - 학부는 가장 좋은 과목 점수순. 학기 데이터가 없으면 None → 원래대로 직업을 되물음
    # ------------------------------------------------------------------
    def _general(self, year: int, term: int | None) -> HandlerResult | None:
        get = getattr(self._src.repo, "semester_picks", None)
        nos = [(year - 1) * 2 + term] if term else [(year - 1) * 2 + 1, (year - 1) * 2 + 2]
        picks = get(nos) if get else []
        if not picks:
            return None
        by_dept: dict[str, list] = {}
        for p in sorted(picks, key=lambda p: (-pick_score(p), p.semester_no, p.name)):
            dept = UNKNOWN_DEPT if p.department in ("미분류", "") else p.department
            if len(by_dept.setdefault(dept, [])) < PICKS_PER_GROUP:
                by_dept[dept].append(p)
        depts = sorted(by_dept, key=lambda d: (d == UNKNOWN_DEPT, -pick_score(by_dept[d][0]), d))
        period = f"{year}-{term}" if term else f"{year}학년"

        def tag(p) -> str:
            parts = [] if term else [f"{year}-{(p.semester_no - 1) % 2 + 1}"]
            parts += [BADGE["전공필수"]] if p.required else []
            parts += [f"선수 {p.unlocks}"] if p.unlocks else []
            return " · ".join(parts)

        def reason(p) -> str:
            bits = [f"뒤 과목 {p.unlocks}개의 선수과목"] if p.unlocks else []
            bits += [f"전공필수인 트랙 {p.required}개"] if p.required else []
            bits += [f"트랙·학과 {p.tracks}곳에서 들음"]
            return f"{p.name}({', '.join(bits)})"

        facts = [f"질문: {period}에 들으면 좋은 과목 (목표 직업·트랙을 말하지 않음 → 교육과정 일반 추천)",
                 "고른 기준: 그 학기 권장 과목 중 뒤 과목의 선수과목인 것, 전공필수인 것, 여러 트랙에서 공통으로 듣는 것",
                 *[f"{d}: {', '.join(reason(p) for p in by_dept[d])}" for d in depts],
                 "목표 직업을 알려 주면 그 직업 로드맵 기준으로 다시 골라 줄 수 있음"]
        top = [by_dept[d][0].name for d in depts[:3]]
        semesters = [{"term": d, "count": len(by_dept[d]), "credits": sum(p.credits or 0 for p in by_dept[d]),
                      "courses": [{"code": "", "name": p.name, "credits": p.credits, "tag": tag(p), "job_related": False}
                                  for p in by_dept[d]]} for d in depts]
        logger.info("    [검색] 직업 없이 %s 일반 추천: 학부 %d곳, 과목 %d개", period, len(depts), len(picks))
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("semester_courses", {"title": f"{period} 추천 과목 (학부별)", "tracks": [], "semesters": semesters})],
            allowed_names={*depts, *(p.name for d in depts for p in by_dept[d])},
            sources=[SourceRef("db", f"교육과정 {period} 권장 과목")],
            fallback_answer=(f"{period}에는 뒤 과목의 바탕이 되는 전공 기초 과목을 먼저 듣는 게 좋아요. "
                             f"학부별로 보면 {', '.join(top)} 같은 과목이에요. 목표 직업을 알려 주시면 그 직업에 맞춰 다시 골라 드릴게요."),
            follow_ups=[f"{n} {year}학년 때 들을 과목" for n in self.example_jobs(2)],
            resolved={"year": year, "term": term},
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
    # 저장된 로드맵이 없을 때: "만드는 중" 카드로 답함 (답변 LLM 안 부름)
    #   - 트랙 세트가 있으면(분석 끝난 직업) 그 세트로 만든다고 알려 줌, 없으면 분석부터 한다고 알려 줌
    #   - 화면이 카드를 받으면 실제로 만들고(상상로드 API), 다 되면 같은 질문을 다시 물음
    # ------------------------------------------------------------------
    def no_roadmap(self, job) -> HandlerResult:
        tracks = self._src.repo.job_tracks(job.code)
        get_reason = getattr(self._src.repo, "job_top_set_reason", None)
        reason = get_reason(job.code) if get_reason and tracks else ""
        logger.info("    [검색] %s: 저장된 로드맵 없음 → 만드는 중 카드 (트랙 세트 %s)", job.name, tracks or "없음, 분석부터")
        if tracks:
            answer = (f"{job.name} 로드맵이 아직 없어서 추천 1위인 {' + '.join(tracks)} 세트로 지금 만들고 있어요."
                      + (f" {reason}" if reason else "")
                      + " 시간이 오래 걸릴 수 있어요. 다 만들어지면 여기에 바로 보여 드릴게요.")
        else:
            answer = (f"{job.name} 로드맵이 아직 없어서 직업 분석부터 해서 지금 만들고 있어요."
                      " 처음 분석하는 직업이라 몇 분 걸릴 수 있어요. 다 만들어지면 여기에 바로 보여 드릴게요.")
        return HandlerResult(
            route=Route.DB,
            cards=[Card("roadmap_building", {"job": {"code": job.code, "name": job.name}, "tracks": tracks})],
            allowed_names={job.name, *tracks},
            sources=[SourceRef("db", f"{job.name} 로드맵 만들기")],
            fixed_answer=answer,
            follow_ups=[f"{job.name}에 필요한 직무"],
            resolved={"job": job.name},
        )
