"""과목 정보 (DB 학수번호별, 빈 칸·없는 과목은 지식그래프)"""
import logging
from app.repositories.search_repository import CourseDetail

from ..models import SEMESTER_NAMES, Card, HandlerResult, Route, SearchQuery, SourceRef
from ..presenters.cards import BADGE, short
from ..sources import SearchSources
from .base import ask_choice

logger = logging.getLogger(__name__)

MAX_SHOWN = 24       # 묶음(같은 말이 들어간 과목들)으로 한 번에 보여 줄 최대 과목 수


# ======================================================================
# 과목 정보 (권장 학기, 트랙별 이수구분, 선수 과목, 설명)
#   - 질문의 말이 여러 과목 이름에 들어 있으면(예: 캡스톤디자인) 그 과목들을 전부 묶음으로 보여 줌
#   - 이름이 같아도 개설하는 곳(학수번호)마다 다른 과목이라 학수번호별로 따로 보여 줌
#   - 질문(이어 묻기 포함)에 트랙이나 직업이 있으면 그 트랙에 속한 / 그 직업 로드맵에 있는 과목만 보여 줌
#   - DB에 비어 있는 값은 같은 학수번호의 지식그래프 값으로 채움, DB에 없는 과목은 지식그래프에서 찾음
# ======================================================================
class CourseInfoHandler:
    def __init__(self, sources: SearchSources):
        self._src = sources

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        match = self._src.names.course_resolver.match(query.course)
        graph_only = False
        if match.kind not in ("one", "group"):
            # DB에서 확정 못 함 → 지식그래프 과목 이름에서 찾음 (확정되면 그 과목, 아니면 DB 후보 → 그래프 후보 순으로 되묻기)
            g_match = self._src.graph.course_resolver.match(query.course)
            if g_match.kind in ("one", "group"):
                match, graph_only = g_match, True
            elif match.kind == "ask" or g_match.kind == "ask":
                candidates = list(match.names or g_match.names)
                return ask_choice("course", candidates, lambda n: f"{n} 언제 들어요?")
            else:
                return None

        names = list(match.names)
        is_group = match.kind == "group"
        term = (query.course or "").strip()
        filled: set[str] = set()        # 지식그래프에서 채운 항목
        variants: list[CourseDetail] = []
        for name in names:
            if graph_only:
                variants += self._src.graph.course_variants(name)
                filled.add("과목 전체")
            else:
                variants += [self._fill_from_graph(v, filled) for v in self._src.repo.course_variants(name)]
        if not variants:
            return None
        if filled:
            logger.info("    [검색] %s: 지식그래프에서 채움 %s", term or names[0], sorted(filled))

        picked, picked_by = self._pick(variants, query)
        if picked_by:
            logger.info("    [검색] %s: %s 기준으로 %d개 중 %d개만", term or names[0], picked_by, len(variants), len(picked))
        shown = picked[:MAX_SHOWN] if is_group else picked
        title = term if is_group else names[0]

        outs = [self._variant_out(v, is_group) for v in shown]
        facts = [f"과목: {title}" + (f" (이 말이 들어간 과목 {len(picked)}개)" if is_group else "")]
        if is_group:
            facts.append("질문한 말이 여러 과목 이름에 들어 있음 → 과목마다 학기를 나눠서 설명할 것")
        elif len(picked) > 1:
            facts.append(f"같은 이름 과목이 {len(picked)}개 있음 (개설하는 곳마다 학기·선수 과목·내용이 다름) → 개설 트랙별로 나눠서 설명할 것")
        if picked_by:
            facts.append(f"질문 기준: {picked_by} (그 기준에 맞는 과목만)")
        for o in outs:
            facts.append(
                f"- [{o['label']}] 학수번호 {o['code']}, {o['credits'] or '?'}학점, 권장 학기 {', '.join(o['semesters']) or '정보 없음'}, "
                f"트랙 {', '.join(t['track'] + ' ' + t['category'] for t in o['tracks']) or '정보 없음'}, "
                f"선수 과목 {', '.join(o['prerequisites']) or '없음'}, 설명: {(o['description'] or '정보 없음')[:(80 if is_group else 200)]}"
            )
        if filled:
            facts.append(f"참고: {', '.join(sorted(filled))}은(는) 학교 교육과정 지식그래프 기준")

        fallback = " / ".join(
            (f"{o['name']}: " if is_group else f"{o['label']}: ") + (', '.join(o['semesters']) or '학기 정보 없음')
            + (f" (선수: {', '.join(o['prerequisites'])})" if o["prerequisites"] and not is_group else "")
            for o in outs[:8]
        )
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("course_info", {"name": title, "group": is_group, "picked_by": picked_by or "",
                                        "total": len(variants), "variants": outs})],
            allowed_names={*names, *(t["track"] for o in outs for t in o["tracks"]), *(p for o in outs for p in o["prerequisites"])},
            sources=([] if graph_only else [SourceRef("db", f"{title} 과목 정보")])
                    + ([SourceRef("graph", f"지식그래프: {', '.join(sorted(filled))}")] if filled else []),
            fallback_answer=f"{title} 권장 학기 — {fallback}",
            follow_ups=[] if is_group else [f"{names[0]} 다음에 들을 과목은?"],
            resolved={"course": title},
        )

    def _fill_from_graph(self, v: CourseDetail, filled: set[str]) -> CourseDetail:
        """DB 과목의 빈 칸을 같은 학수번호의 지식그래프 값으로 채움"""
        g = self._src.graph.variant(v.code)
        if g is None:
            return v
        semesters, tracks, prereqs, desc = v.semesters, v.tracks, v.prerequisites, v.description
        if not semesters and g.semesters:
            semesters = g.semesters
            filled.add("권장 학기")
        if not prereqs and g.prerequisites:
            prereqs = g.prerequisites
            filled.add("선수 과목")
        if not tracks and g.tracks:
            tracks = g.tracks
            filled.add("트랙")
        if not desc and g.description:
            desc = g.description
            filled.add("설명")
        return CourseDetail(v.code, v.name, v.credits, desc, semesters, tracks, prereqs)

    def _pick(self, variants: list[CourseDetail], query: SearchQuery) -> tuple[list[CourseDetail], str | None]:
        """트랙이나 직업 기준으로 고름 (맞는 게 없으면 전부)"""
        if len(variants) <= 1:
            return variants, None
        if query.track:
            track, _ = self._src.names.track_resolver.resolve(query.track)
            if track:
                hit = [v for v in variants if any(t == track for t, _ in v.tracks)]
                if hit:
                    return hit, track
        if query.job:
            job, _ = self._src.names.job_resolver.resolve(query.job)
            if job:
                codes = {c.code for c in self._src.repo.job_roadmap(self._src.names.jobs[job].code)}
                hit = [v for v in variants if v.code in codes]
                if hit:
                    return hit, f"{job} 로드맵"
        return variants, None

    @staticmethod
    def _variant_out(v: CourseDetail, group: bool = False) -> dict:
        tracks = [t for t, _ in v.tracks]
        label = (" · ".join(tracks[:2]) + (f" 외 {len(tracks) - 2}" if len(tracks) > 2 else "")) if tracks else v.code
        return {
            "name": v.name, "code": v.code, "label": v.name if group else label, "credits": v.credits,
            "semesters": [SEMESTER_NAMES[s - 1] for s in v.semesters if 1 <= s <= 8],
            "tracks": [{"track": t, "category": c, "tag": BADGE.get(c, "")} for t, c in v.tracks],
            "prerequisites": v.prerequisites, "description": short(v.description or "", 160),
        }
