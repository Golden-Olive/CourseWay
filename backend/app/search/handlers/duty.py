"""직무(NCS 세분류) 정보 (DB, 능력단위는 NCS 파일, 빈 칸은 지식그래프)"""
import logging
from app.repositories.search_repository import CourseDetail, CourseRow, DutyDetail, JobRow

from ..models import SEMESTER_NAMES, Card, HandlerResult, Route, SearchQuery, SourceRef
from ..presenters.cards import BADGE, CATEGORY_ORDER, course_line, course_out, semester_out, short
from ..sources import SearchSources
from .base import JobHandlerBase, ask_choice

logger = logging.getLogger(__name__)


# ======================================================================
# 직무 정보 (NCS 세분류: 분류, 능력단위, 관련 과목, 이 직무를 가진 직업)
#   - DB에 관련 과목·능력단위가 없으면 지식그래프(직무 → 능력단위 ← 과목)로 채움
# ======================================================================
class DutyInfoHandler:
    MAX_UNITS = 12
    MAX_COURSES = 8
    MAX_JOBS = 8

    def __init__(self, sources: SearchSources):
        self._src = sources

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        name, candidates = self._src.names.duty_resolver.resolve(query.duty)
        if not name:
            if candidates:
                return ask_choice("duty", candidates, lambda n: f"{n} 직무는 뭐 배워?")
            return None
        d = self._src.repo.duty_detail(name)
        if d is None:
            return None
        if not d.units and self._src.ncs.duty_units.get(d.code):
            d = DutyDetail(d.code, d.name, d.path, self._src.ncs.duty_units[d.code], d.courses, d.jobs)
        from_graph = []
        g = self._src.graph.repo
        if g is not None and (not d.courses or not d.units):
            courses, units = d.courses, d.units
            if not courses:
                cat = self._src.graph.catalog
                names = {}
                for code in g.course_codes_of_duty(d.code):
                    cname = cat.courses[code].name if cat and code in cat.courses else None
                    if cname:
                        names[cname] = max(names.get(cname, 0.0), g.course_weight_of_duty(d.code, code))
                courses = sorted(names.items(), key=lambda x: (-x[1], x[0]))
                if courses:
                    from_graph.append("관련 과목")
            if not units:
                units = g.units_of_duty(d.code)
                if units:
                    from_graph.append("능력단위")
            d = DutyDetail(d.code, d.name, d.path, units, courses, d.jobs)
        if from_graph:
            logger.info("    [검색] %s 직무: 지식그래프에서 채움 %s", d.name, from_graph)
        if not (d.units or d.courses or d.jobs):
            logger.info("    [검색] %s 직무: 능력단위·과목·직업 모두 없음 → 다음 단계로", d.name)
            return None

        courses = d.courses[: self.MAX_COURSES]
        facts = [
            f"직무(NCS 세분류): {d.name} ({' > '.join(d.path) or '분류 정보 없음'})",
            f"능력단위: {', '.join(d.units[: self.MAX_UNITS]) or '정보 없음'}",
            f"한성대 관련 과목(기여도): {', '.join(f'{n}({round(w * 100)}%)' for n, w in courses) or '정보 없음'}",
            f"이 직무를 가진 직업: {', '.join(d.jobs[: self.MAX_JOBS]) or '정보 없음'}",
        ]
        if from_graph:
            facts.append(f"참고: {', '.join(from_graph)}은(는) 지식그래프 기준")
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("duty_info", {"code": d.code, "name": d.name, "path": d.path,
                                      "units": d.units[: self.MAX_UNITS],
                                      "courses": [{"name": n, "tag": f"{round(w * 100)}%"} for n, w in courses],
                                      "jobs": d.jobs[: self.MAX_JOBS]})],
            allowed_names={d.name, *d.units, *(n for n, _ in courses), *d.jobs},
            sources=[SourceRef("db", f"{d.name} 직무 정보")]
                    + ([SourceRef("graph", f"지식그래프: {', '.join(from_graph)}")] if from_graph else []),
            fallback_answer=f"{d.name} 직무의 능력단위: {', '.join(d.units[:5]) or '정보 없음'}",
            follow_ups=([f"{d.jobs[0]} 로드맵 보여줘"] if d.jobs else [])
                       + ([f"{courses[0][0]} 언제 들어요?"] if courses else []),
            resolved={"duty": d.name},
        )
