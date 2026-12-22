"""비교과 질문 (DB programs + 비교과 추천 서비스)

- 직업이 나오면 → 비교과 추천 서비스로 그 직업의 직업공통능력 영역별 추천 (GET /extracurricular와 같은 계산)
  - 그 직업의 능력 점수가 저장돼 있지 않으면 그때 AI로 계산하고 저장 (처음 한 번 몇 초)
- 직업이 없거나 DB에 없는 직업이면(예: "개발자") → 비교과 목록에서 바로 고름
  - "신청·모집·마감·지금" → 지금 신청할 수 있는 것 (마감 가까운 순)
  - "포인트·점수" → 포인트 높은 순
  - 그 밖 → 지금 신청할 수 있는 것을 포인트순, 없으면 전체 포인트순
  - 끝에 예시 직업 질문을 붙여 직업 기준 추천으로 이어지게 함
- 로그인 학생의 이수 내역은 반영하지 않음 (검색 API는 토큰을 받지 않음, 상상로드 화면에서 반영)
- 비교과 서비스는 밖에서 넣음 (search가 competency 구현을 직접 알지 않게)
  필요한 것: list_programs() → [Program], recommend(Job) → 결과.abilities
"""
import logging
from datetime import datetime, timedelta, timezone

from app.domain.models import Job

from ..models import Card, HandlerResult, Route, SearchQuery, SourceRef
from ..sources import SearchSources
from .base import JobHandlerBase

logger = logging.getLogger(__name__)

KST = timedelta(hours=9)                 # programs 시간은 UTC로 저장됨
LIST_SIZE = 8                            # 직업 없을 때 보여 줄 수
PER_ABILITY = 4                          # 직업 있을 때 영역마다 보여 줄 수
OPEN_WORDS = ("신청", "모집", "마감", "지금", "요즘", "이번")
POINT_WORDS = ("포인트", "점수", "많이 주는")


def _kst_date(dt: datetime | None) -> str:
    return (dt + KST).strftime("%m/%d") if dt else ""


def program_out(p, score: float | None = None) -> dict:
    return {"id": p.id, "title": p.title, "type": p.category, "point": p.point, "url": p.url,
            "applyEnd": _kst_date(p.apply_end), "score": round(score, 2) if score is not None else None}


def _is_open(p, now: datetime) -> bool:
    return bool(p.apply_end) and p.apply_end >= now and (p.apply_start is None or p.apply_start <= now)


class ExtracurricularHandler(JobHandlerBase):
    def __init__(self, sources: SearchSources, extracurricular):
        super().__init__(sources)
        self._extra = extracurricular

    def handle(self, query: SearchQuery) -> HandlerResult | None:
        if self._extra is None:
            return None
        if query.job:
            job, early = self._job(query, lambda n: f"{n} 준비에 도움 되는 비교과")
            if early is not None:
                return early
            if job is not None:
                return self._for_job(job)
        return self._listing(query)

    # ------------------------------------------------------------------
    # 직업 기준: 직업공통능력 영역 3개 + 영역별 비교과
    # ------------------------------------------------------------------
    def _for_job(self, job) -> HandlerResult | None:
        result = self._extra.recommend(Job(job.code, job.name))
        abilities = [a for a in result.abilities if a.programs]
        if not abilities:
            logger.info("    [검색] %s: 추천할 비교과 없음 → 목록으로", job.name)
            return None
        groups = [{"label": f"{a.area_name} · {a.competency}" if a.competency else a.area_name,
                   "programs": [program_out(p, s) for p, s in a.programs[:PER_ABILITY]]} for a in abilities]
        facts = [f"직업: {job.name}",
                 "고른 방법: 이 직업에 중요한 직업공통능력 영역 3개를 고르고, 영역마다 그 능력을 기르는 비교과를 점수순으로"]
        for a in abilities:
            names = ", ".join(f"{p.title}({p.point}점)" for p, _ in a.programs[:PER_ABILITY])
            facts.append(f"{a.area_name}({a.competency}, 이유: {a.reason}): {names}")
        top = [a.programs[0][0].title for a in abilities]
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("program_list", {"title": f"{job.name} 준비에 도움 되는 비교과",
                                         "job": {"code": job.code, "name": job.name}, "groups": groups})],
            allowed_names={job.name, *(a.area_name for a in abilities), *(p.title for a in abilities for p, _ in a.programs)},
            sources=[SourceRef("db", f"{job.name} 비교과 추천")],
            fallback_answer=(f"{job.name}에게 중요한 {', '.join(a.area_name for a in abilities)}을 기르는 비교과를 골랐어요. "
                             f"예를 들면 {', '.join(top)} 같은 프로그램이에요."),
            follow_ups=[f"{job.name} 로드맵 보여줘", "지금 신청할 수 있는 비교과"],
            resolved={"job": job.name},
        )

    # ------------------------------------------------------------------
    # 직업 없이: 신청 가능·포인트순
    # ------------------------------------------------------------------
    def _listing(self, query: SearchQuery) -> HandlerResult | None:
        programs = self._extra.list_programs()
        if not programs:
            return None
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        q = query.question
        open_now = [p for p in programs if _is_open(p, now)]
        if any(w in q for w in OPEN_WORDS):
            mode, picked = "open", sorted(open_now, key=lambda p: (p.apply_end, -p.point))
        elif any(w in q for w in POINT_WORDS):
            mode, picked = "point", sorted(programs, key=lambda p: (-p.point, p.id))
        else:
            mode, picked = "default", sorted(open_now or programs, key=lambda p: (-p.point, p.id))
        picked = picked[:LIST_SIZE]
        title = {"open": "지금 신청할 수 있는 비교과", "point": "포인트가 높은 비교과",
                 "default": "지금 신청할 수 있는 비교과" if open_now else "포인트가 높은 비교과"}[mode]
        unknown_job = query.job and query.job not in self._src.names.jobs
        examples = self.example_jobs(2)
        if not picked:
            return HandlerResult(route=Route.DB, fixed_answer="지금 신청할 수 있는 비교과가 없어요.",
                                 follow_ups=["포인트 많이 주는 비교과"] + [f"{n} 준비에 도움 되는 비교과" for n in examples[:1]])
        facts = [f"보여 주는 것: {title} (총 {len(programs)}개 중 {len(picked)}개)",
                 *[f"{p.title} ({p.category}, {p.point}점" + (f", 신청 마감 {_kst_date(p.apply_end)}" if p.apply_end else "") + ")"
                   for p in picked],
                 "목표 직업을 알려 주면 그 직업에 필요한 능력 기준으로 골라 줄 수 있음"]
        if unknown_job:
            facts.insert(0, f"질문의 '{query.job}'은 학교 직업 목록에 없는 이름이라 직업 기준으로 고르지 않음")
        lead = (f"'{query.job}'은 직업 목록에 없어서 직업 기준 대신 " if unknown_job else "") + f"{title}를 골랐어요."
        return HandlerResult(
            route=Route.DB,
            facts="\n".join(facts),
            cards=[Card("program_list", {"title": title, "groups": [{"label": "", "programs": [program_out(p) for p in picked]}]})],
            allowed_names={*(p.title for p in picked), *examples},
            sources=[SourceRef("db", "비교과 목록")],
            fallback_answer=f"{lead} 목표 직업을 알려 주시면 그 직업에 필요한 능력 기준으로 다시 골라 드릴게요.",
            follow_ups=[f"{n} 준비에 도움 되는 비교과" for n in examples],
        )
