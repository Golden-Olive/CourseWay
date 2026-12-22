"""빈 학기 채우기 (학기 배치가 끝난 뒤, 학점이 적은 학기를 웹 검색 + LLM으로 채움)

언제: 로드맵을 만들 때 7단계로 한 번 (ComboRoadmapBuilder → fill_report, 요청 때 실시간)
      * fill_empty_semesters(맨 아래)는 예전 배치용 (여러 직업 한꺼번에, 예상 비용 + y/N) — 지금 배치는 로드맵을 안 만들어서 안 씀
어떤 학기: 학점이 LOW_CREDITS(9) 미만인 학기 (0학점 포함), 학점이 적은 학기부터
얼마나: 학기마다 TARGET_CREDITS(18)까지, 한 학기 최대 21학점, 로드맵 전체 MAX_TOTAL(130)학점을 넘지 않게
LLM에게 넘기는 정보: 직업, 한성대학교, 직업의 직무, CRAG로 뽑힌 직업 관련 과목, 웹 검색 결과
고를 목록: 한성대 전체 과목 중 (추천 트랙 제한 없음)
  - 아직 로드맵에 없는 과목 (이름이 같은 과목도 제외)
  - 그 학기에 들을 수 있는 과목 (열리는 학기 규칙: roadmap_planner.can_take)
  - 선수 과목이 그 학기보다 뒤에 있지 않은 과목
  - 남은 학점 안에 들어가는 과목
무조건 채우기:
  1. 웹 검색 (결과가 없으면 검색어를 바꿔 한 번 더)
  2. LLM이 목록 번호에서 고름 → 검증 (목록에 없는 번호, 남은 학점을 넘는 과목은 버림)
  3. 아직 모자라면 LLM에게 한 번 더 요청
  4. 그래도 모자라면 CRAG 과목과 이름이 가장 비슷한 과목으로 채움
  - 고른 과목의 이유는 "웹 보충"
"""
import logging
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Protocol

from app.domain.models import Job, RoadmapCourse
from app.repositories.track_catalog import TrackCatalog, same_course_key

from .roadmap_planner import SEMESTER_NAMES, can_take

logger = logging.getLogger(__name__)

LOW_CREDITS = 9            # 이 학점 미만인 학기를 채움
TARGET_CREDITS = 18        # 학기마다 이 학점까지 채움
MAX_CREDITS = 21           # 한 학기 최대 학점
MAX_TOTAL = 130            # 로드맵 전체 최대 학점 (졸업 학점)
LLM_TRIES = 2              # LLM에게 고르라고 하는 최대 횟수 (모자라면 한 번 더)
DESC_CHARS = 60            # 목록 과목 설명은 앞 60자만
WEB_DOC_CHARS = 300        # 웹 근거 문서 하나당 글자 수
WEB_CHARS = 1500           # 예상 비용 계산용: 웹 근거 글자 수 어림값
OUT_TOKENS_PER_CALL = 300  # 예상 비용 계산용: 응답 토큰 어림값
PRICES = {                 # 100만 토큰당 달러 (입력, 출력)
    "gpt-5.6-luna": (0.20, 1.20),
    "gpt-5.4-mini": (0.75, 4.50),
}
JOB_REASON = "직업 관련"   # roadmap_composer가 CRAG 과목에 붙이는 이유
REASON = "웹 보충"


# ======================================================================
# 7단계 빈 학기 채우기 약속 (Strategy): 로드맵을 만드는 쪽(ComboRoadmapBuilder)은 이것만 앎
#   - fill_report: report.placements(과목 → 학기)를 고쳐서 채우고, report.reasons·fills에 기록
#   - 지금 구현: SemesterFiller (웹 검색 + AI)
#   - 나중에 비용 없는 방식(그래프 점수)을 테스트할 때 같은 약속으로 하나 더 만들어 갈아 끼우면 됨
# ======================================================================
class SemesterFillStrategy(Protocol):
    def fill_report(self, job: Job, report) -> None: ...


@dataclass
class Gap:
    """채울 학기 하나"""
    job: Job
    report: object           # BuildReport (순환 import를 피하려고 타입만 적음)
    semester: int            # 1~8
    room: int                # 채울 수 있는 학점
    candidates: list[tuple[str, str]]   # [(과목 코드, 트랙·이수구분 글)]


class SemesterFiller:
    PROMPT = (
        '한성대학교 학생이 "{job}" 직업을 목표로 {semester} 학기에 들을 과목을 고른다.\n'
        "- 반드시 아래 목록 번호에서만 고를 것 (목록은 한성대학교에서 그 학기에 들을 수 있는 과목)\n"
        "- 고른 과목의 학점 합계는 {room}학점 이하, 가능한 한 {room}학점에 가깝게 채울 것\n"
        "- 직무와 직업 관련 과목(CRAG)과 이어지는 과목, 웹 근거에서 추천하는 과목을 우선\n"
        "- reason은 고른 이유 한 문장\n\n"
        "직업의 직무: {duties}\n"
        "직업 관련 과목 (CRAG로 찾음): {crag}\n"
        "{picked}\n"
        "목록:\n{candidates}\n\n"
        "웹 근거:\n{web}\n\n"
        '형식: {{"picks": [{{"idx": 1, "reason": "이유"}}]}}'
    )

    def __init__(self, catalog: TrackCatalog, llm=None, web=None, model: str = ""):
        self._cat = catalog
        self._llm = llm
        self._web = web
        self._model = model
        self._desc: dict[str, str] | None = None

    # ------------------------------------------------------------------
    # 7단계 한 번에: 채울 학기 찾기 → 학기마다 채우기 (SemesterFillStrategy 구현)
    # ------------------------------------------------------------------
    def fill_report(self, job: Job, report) -> None:
        for gap in self.gaps(job, report):
            self.fill(gap)

    # ------------------------------------------------------------------
    # 채울 학기 찾기 (LLM 호출 없음)
    # ------------------------------------------------------------------
    def gaps(self, job: Job, report) -> list[Gap]:
        placements: dict[str, int] = getattr(report, "placements", {}) or {}
        if not placements:
            return []
        load = self._load(placements)
        budget = MAX_TOTAL - sum(load.values())
        found = []
        for sem in sorted(range(1, 9), key=lambda s: (load[s], s)):
            if load[sem] >= LOW_CREDITS or budget <= 0:
                continue
            room = min(TARGET_CREDITS - load[sem], MAX_CREDITS - load[sem], budget)
            candidates = self._fit(self._candidates(placements, sem), room)
            if room <= 0 or not candidates:
                logger.info("    [빈 학기] %s %s: 학교 전체에 들을 수 있는 과목이 없음", job.name, SEMESTER_NAMES[sem - 1])
                continue
            found.append(Gap(job, report, sem, room, candidates))
            budget -= room
        return found

    def _fit(self, candidates: list[tuple[str, str]], room: int) -> list[tuple[str, str]]:
        """남은 학점 안에 들어가는 과목만"""
        return [(code, t) for code, t in candidates if 0 < self._credit(code) <= room]

    def _credit(self, code: str) -> int:
        c = self._cat.courses.get(code)
        return (c.credit or 0) if c else 0

    def _load(self, placements: dict[str, int]) -> dict[int, int]:
        load = {s: 0 for s in range(1, 9)}
        for code, sem in placements.items():
            load[sem] += self._credit(code)
        return load

    def _candidates(self, placements: dict[str, int], sem: int) -> list[tuple[str, str]]:
        """한성대 전체 과목 중 그 학기에 들을 수 있는 과목 (추천 트랙 제한 없음)"""
        cat = self._cat
        taken = {same_course_key(cat.courses[c].name) for c in placements if c in cat.courses}
        out: dict[str, str] = {}
        for code, c in sorted(cat.courses.items()):
            if code in placements or not c.credit:
                continue
            key = same_course_key(c.name)
            if key in taken:
                continue
            rc = RoadmapCourse(code, c.credit, cat.semester_no(code), term=cat.offer_term(code))
            if not can_take(rc, sem):
                continue
            if any(p in placements and placements[p] >= sem for p in cat.prerequisites(code)):
                continue
            taken.add(key)                       # 이름이 같은 과목은 하나만
            tracks = cat.tracks_of_course(code)
            out[code] = (f"{cat.tracks[tracks[0][0]].name} {tracks[0][1]}"
                         if tracks and tracks[0][0] in cat.tracks else "")
        return list(out.items())

    # ------------------------------------------------------------------
    # 예상 비용 (실제로 보낼 글자 수로 계산, 한국어 1글자 ≈ 1토큰으로 어림)
    #   - LLM에게 한 번 더 요청하는 경우는 빼고 학기마다 1번으로 계산
    # ------------------------------------------------------------------
    def estimate(self, gaps: list[Gap]) -> tuple[int, int, float | None]:
        tokens_in = sum(len(self._prompt(g, g.candidates, g.room, "", [])) + WEB_CHARS for g in gaps)
        tokens_out = OUT_TOKENS_PER_CALL * len(gaps)
        price = PRICES.get(self._model)
        cost = (tokens_in * price[0] + tokens_out * price[1]) / 1_000_000 if price else None
        return tokens_in, tokens_out, cost

    # ------------------------------------------------------------------
    # 학기 하나 채우기 → 추가한 과목 코드 목록 (report.placements, reasons, fills를 바꿈)
    # ------------------------------------------------------------------
    def fill(self, gap: Gap) -> list[str]:
        report = gap.report
        placements = report.placements
        sem_name = SEMESTER_NAMES[gap.semester - 1]
        load = self._load(placements)
        room = min(gap.room, MAX_CREDITS - load[gap.semester], MAX_TOTAL - sum(load.values()))
        candidates = self._fit([c for c in gap.candidates if c[0] not in placements], room)
        if room <= 0 or not candidates:
            logger.info("    [빈 학기] %s %s: 앞 학기를 채우고 나니 남은 학점에 맞는 과목이 없음 → 건너뜀", gap.job.name, sem_name)
            return []

        # 1. 웹 검색 (결과가 없으면 검색어를 바꿔 한 번 더)
        query = f"{gap.job.name} 되려면 한성대학교 {sem_name[0]}학년 {sem_name[2]}학기 수강 과목"
        docs = self._search(query)
        if not docs:
            query = f"{gap.job.name} 한성대학교 추천 과목"
            docs = self._search(query)
        web_text = "\n".join(f"[웹{i}] {d.content[:WEB_DOC_CHARS]}" for i, d in enumerate(docs, 1)) or "(없음)"

        picks: list[dict] = []
        used = 0

        def take(code: str, reason: str, how: str) -> None:
            nonlocal used
            placements[code] = gap.semester
            report.reasons[code] = REASON
            used += self._credit(code)
            picks.append({"code": code, "name": self._cat.courses[code].name, "reason": reason, "how": how})

        # 2~3. LLM이 고름 (모자라면 한 번 더)
        for _ in range(LLM_TRIES):
            left = self._fit([c for c in candidates if c[0] not in placements], room - used)
            if not left:
                break
            try:
                result = self._llm.chat_json(self._prompt(gap, left, room - used, web_text, picks))
            except Exception as e:
                logger.warning("    [빈 학기] %s %s: LLM 실패 (%s)", gap.job.name, sem_name, e)
                break
            before = used
            for item in result.get("picks") or []:
                try:
                    idx = int(item.get("idx"))
                except (TypeError, ValueError, AttributeError):
                    continue
                if not 1 <= idx <= len(left):
                    logger.info("    [빈 학기] 목록에 없는 번호라서 버림: %s", idx)
                    continue
                code = left[idx - 1][0]
                if code in placements or used + self._credit(code) > room:
                    continue
                take(code, str(item.get("reason", "")), "llm")
            if used == before:
                break                                   # 이번에 하나도 못 골랐으면 더 물어봐도 같음

        # 4. 그래도 모자라면 CRAG 과목과 이름이 가장 비슷한 과목으로 채움
        crag_names = [self._cat.courses[c].name for c in self._crag_courses(report)]
        rest = [c for c, _ in self._fit([c for c in candidates if c[0] not in placements], room - used)]
        rest.sort(key=lambda code: (-self._similarity(self._cat.courses[code].name, crag_names), code))
        for code in rest:
            if used + self._credit(code) <= room:
                take(code, "직업 관련 과목과 이름이 비슷해서 채움", "similar")

        report.fills.append({
            "semester": sem_name,
            "query": query,
            "picks": picks,
            "documents": [{"content": d.content, "url": d.url} for d in docs],
        })
        logger.info("    [빈 학기] %s %s: %d학점 채움 %s", gap.job.name, sem_name, used,
                    [p["name"] + ("" if p["how"] == "llm" else "(이름 비슷)") for p in picks])
        return [p["code"] for p in picks]

    def _search(self, query: str) -> list:
        if self._web is None:
            return []
        try:
            return self._web.retrieve(query)
        except Exception as e:
            logger.warning("    [빈 학기] 웹 검색 실패 (%s)", e)
            return []

    @staticmethod
    def _similarity(name: str, others: list[str]) -> float:
        key = same_course_key(name)
        return max((SequenceMatcher(None, key, same_course_key(o)).ratio() for o in others), default=0.0)

    @staticmethod
    def _crag_courses(report) -> list[str]:
        """로드맵에 들어간 직업 관련 과목 (CRAG로 찾은 과목)"""
        return [code for code, reason in report.reasons.items() if reason == JOB_REASON]

    def _prompt(self, gap: Gap, candidates, room: int, web_text: str, picks: list[dict]) -> str:
        desc = self._descriptions()
        lines = []
        for i, (code, track_isu) in enumerate(candidates, 1):
            c = self._cat.courses[code]
            extra = f", {track_isu}" if track_isu else ""
            lines.append(f"[{i}] {c.name} ({c.credit}학점{extra}): {(desc.get(code) or '')[:DESC_CHARS]}")
        crag = [self._cat.courses[c].name for c in self._crag_courses(gap.report) if c in self._cat.courses]
        picked = f"이미 고른 과목: {', '.join(p['name'] for p in picks)}\n" if picks else ""
        return self.PROMPT.format(
            job=gap.job.name, semester=SEMESTER_NAMES[gap.semester - 1], room=room,
            duties=", ".join(getattr(gap.report, "duties", []) or []) or "(없음)",
            crag=", ".join(crag) or "(없음)", picked=picked,
            candidates="\n".join(lines), web=web_text or "(없음)",
        )

    def _descriptions(self) -> dict[str, str]:
        if self._desc is None:
            from .base_data import load_courses   # 처음 쓸 때만 그래프 과목 파일을 읽음
            self._desc = {c["code"]: c["description"] or "" for c in load_courses()}
        return self._desc


# ======================================================================
# 배치 맨 끝에서 한 번: 빈 학기 모으기 → 예상 비용 + y/N → 채우기 → 다시 저장
#   save(job, placements, added_codes): 그 직업 로드맵을 다시 저장하는 함수 (build_links가 넘겨줌)
# ======================================================================
def fill_empty_semesters(jobs, reports, filler: SemesterFiller, save, yes: bool = False) -> None:
    gaps = [g for job, r in zip(jobs, reports) if r.done for g in filler.gaps(job, r)]
    if not gaps:
        logger.info("[빈 학기 채우기] 채울 학기 없음 (학점 %d 미만 학기 없음 또는 들을 수 있는 과목 없음)", LOW_CREDITS)
        return

    by_job: dict[str, list[Gap]] = {}
    for g in gaps:
        by_job.setdefault(g.job.id, []).append(g)
    tokens_in, tokens_out, cost = filler.estimate(gaps)
    examples = " / ".join(
        f"{gs[0].job.name} {', '.join(SEMESTER_NAMES[g.semester - 1] for g in gs)}" for gs in list(by_job.values())[:5]
    )
    print(f"\n[빈 학기 채우기] 직업 {len(by_job)}개, 학기 {len(gaps)}개 (학점 {LOW_CREDITS} 미만, 전체 {MAX_TOTAL}학점까지)")
    print(f"  예: {examples}")
    print(f"  호출 약 {len(gaps)}번 (모자라면 학기마다 1번 더), 입력 토큰 대략 {tokens_in:,}, 출력 토큰 대략 {tokens_out:,}")
    print(f"  예상 비용 약 ${cost:.3f}" if cost is not None else "  예상 비용: 모델 가격을 몰라서 계산 못 함 (semester_filler.PRICES)")
    if not yes:
        try:
            answer = input("빈 학기를 웹 검색으로 채울까요? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in ("y", "yes"):
            logger.info("[빈 학기 채우기] 건너뜀")
            return

    for gs in by_job.values():
        added = [code for g in gs for code in filler.fill(g)]
        if added:
            save(gs[0].job, gs[0].report.placements, added)
