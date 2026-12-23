"""AI 매칭 2가지 (사전 저장 단계에서 전부, 안 했으면 필요할 때 그때)

1. ProgramMatcher     : 비교과 프로그램 → 직업공통능력 하위능력 1~5개 (점수 0~1 + 이유)
                        - 프로그램 BATCH개마다 LLM 1번, WORKERS개씩 동시에
                        - 프로그램마다 최소 1개는 고르게 함 → DB에 행이 생겨서 "매칭 끝남"으로 보임 (다시 안 물어봄)
2. JobCompetencyScorer: 직업 → 하위능력 21개 전부 점수 (+ 높은 것은 이유)
                        - 근거: 그 직업의 NCS 직무(세분류)와 능력단위 이름 (input/ncs_job_titles_map.csv, ncs_clpos_unit.csv)
                        - 45초 직업 분석(직무 → 과목)이 없어도 계산됨
- LLM이 실패하면 빈 결과 → 저장하지 않음 → 다음에 다시 시도
- 아래 하위능력 코드 목록에 없는 코드는 버림
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from app.crag.interfaces import LLM
from app.helpers.failure_log import record_failure
from app.repositories.ncs_files import load_duty_units, load_job_duties

from .models import Competency, CompetencyScore, Program

logger = logging.getLogger(__name__)

BATCH = 8                # LLM 1번에 매칭할 프로그램 수
WORKERS = 4              # 동시에 보내는 LLM 요청 수
MAX_PER_PROGRAM = 5      # 프로그램 하나에 고르는 하위능력 최대 수
REASON_SCORE = 0.6       # 직업 점수가 이 이상이면 이유를 씀
DUTIES_PER_JOB = 6       # 직업 근거로 넘기는 NCS 직무 수
UNITS_PER_DUTY = 8       # 직무마다 넘기는 능력단위 수


def competency_lines(competencies: list[Competency]) -> str:
    return "\n".join(f"- {c.code} {c.name} ({c.area_name}): {c.description}" for c in competencies)


def _score(value) -> float | None:
    try:
        return min(max(float(value), 0.0), 1.0)
    except (TypeError, ValueError):
        return None


def _parse_scores(raw, known: set[str]) -> list[CompetencyScore]:
    """[{code, score, reason}] → 점수 높은 순 (모르는 코드·중복·점수 없음은 버림)"""
    best: dict[str, CompetencyScore] = {}
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        code, score = str(item.get("code") or "").strip(), _score(item.get("score"))
        if code not in known or score is None:
            continue
        if code not in best or score > best[code].score:
            best[code] = CompetencyScore(code, score, str(item.get("reason") or "").strip())
    return sorted(best.values(), key=lambda s: (-s.score, s.code))


# ======================================================================
# 1. 비교과 프로그램 → 하위능력
# ======================================================================
class ProgramMatcher:
    PROMPT = (
        "한성대학교 비교과 프로그램이 NCS 직업기초능력(직업공통능력)의 어떤 하위능력을 기르는지 매긴다.\n"
        "- 프로그램마다 관련 있는 하위능력을 1~{max}개 고르고, 점수(0~1)와 이유(한 문장, 40자 안팎, 해요체)를 쓸 것\n"
        "- 점수: 1.0 프로그램의 주된 목적, 0.7 많이 기름, 0.4 조금 기름. 관련이 약하면 고르지 말 것 (최소 1개는 고를 것)\n"
        "- 아래 목록의 코드만 쓸 것\n\n"
        "하위능력:\n{competencies}\n\n"
        "프로그램:\n{items}\n\n"
        '형식: {{"items": [{{"no": 1, "competencies": [{{"code": "000101", "score": 0.8, "reason": "..."}}]}}]}}'
    )

    def __init__(self, llm: LLM | None, batch: int = BATCH, workers: int = WORKERS):
        self._llm = llm
        self._batch = batch
        self._workers = workers

    def match(self, programs: list[Program], competencies: list[Competency]) -> dict[int, list[CompetencyScore]]:
        """프로그램 id → 점수 목록 (LLM이 실패한 묶음의 프로그램은 빠짐)"""
        if self._llm is None or not programs or not competencies:
            return {}
        parts = [programs[i:i + self._batch] for i in range(0, len(programs), self._batch)]
        lines = competency_lines(competencies)
        known = {c.code for c in competencies}
        out: dict[int, list[CompetencyScore]] = {}
        with ThreadPoolExecutor(max_workers=self._workers) as pool:
            for result in pool.map(lambda part: self._ask(part, lines, known), parts):
                out.update(result)
        logger.info("[비교과 매칭] 프로그램 %d개 중 %d개 매칭 (LLM %d번)", len(programs), len(out), len(parts))
        return out

    def _ask(self, part: list[Program], lines: str, known: set[str]) -> dict[int, list[CompetencyScore]]:
        items = "\n".join(
            f"[{no}] {p.title} (분류: {p.category or '없음'}) 요약: {p.summary or '없음'}" for no, p in enumerate(part, 1))
        try:
            result = self._llm.chat_json(self.PROMPT.format(max=MAX_PER_PROGRAM, competencies=lines, items=items))
        except Exception as e:
            logger.warning("[비교과 매칭] LLM 실패 → 이 묶음은 다음에 다시 (%s)", e)
            record_failure("competency", "비교과 " + ", ".join(p.title for p in part), e)
            return {}
        out = {}
        for item in result.get("items") or []:
            try:
                no = int(item.get("no"))
            except (TypeError, ValueError, AttributeError):
                continue
            scores = _parse_scores(item.get("competencies"), known)[:MAX_PER_PROGRAM]
            if 1 <= no <= len(part) and scores:
                out[part[no - 1].id] = scores
        return out


# ======================================================================
# 2. 직업 → 하위능력 21개
# ======================================================================
@lru_cache(maxsize=1)
def _ncs_tables():
    return load_job_duties(), load_duty_units()


def job_ncs_evidence(job_code: str) -> list[tuple[str, list[str]]]:
    """직업 → [(NCS 직무 이름, 능력단위 이름들)] (매핑 파일 기준, 직책이 많은 직무부터). 파일이 없으면 빈 목록"""
    try:
        job_duties, duty_units = _ncs_tables()
    except (FileNotFoundError, KeyError) as e:
        logger.warning("[직업공통능력] NCS 매핑 파일을 못 읽음 → 직업 이름으로만 판단 (%s)", e)
        return []
    rows = job_duties.get(job_code, [])[:DUTIES_PER_JOB]
    return [(r.duty_name, duty_units.get(r.duty_code, [])[:UNITS_PER_DUTY]) for r in rows]


class JobCompetencyScorer:
    PROMPT = (
        '"{job}" 직업에 필요한 NCS 직업기초능력(직업공통능력) 하위능력을 매긴다.\n'
        "- 아래 하위능력 {n}개 모두에 점수(0~1)를 줄 것: 1.0 꼭 필요, 0.5 보통, 0.1 거의 안 씀\n"
        "- 점수 {reason_score} 이상은 이유(한 문장, 40자 안팎, 해요체)를 쓸 것. 직업의 직무를 근거로\n"
        "- 아래 목록의 코드만 쓸 것\n\n"
        "직업의 NCS 직무(세분류)와 능력단위:\n{duties}\n\n"
        "하위능력:\n{competencies}\n\n"
        '형식: {{"items": [{{"code": "000101", "score": 0.8, "reason": "..."}}]}}'
    )

    def __init__(self, llm: LLM | None, evidence=job_ncs_evidence):
        self._llm = llm
        self._evidence = evidence

    def score(self, job_code: str, job_name: str, competencies: list[Competency]) -> list[CompetencyScore]:
        """하위능력 전부 (점수 높은 순, 답에 빠진 능력은 0점). LLM 실패면 빈 목록"""
        if self._llm is None or not competencies:
            return []
        duties = self._evidence(job_code)
        text = "\n".join(f"- {name}: {', '.join(units) or '능력단위 없음'}" for name, units in duties) or "- (매핑된 직무 없음, 직업 이름으로 판단)"
        try:
            result = self._llm.chat_json(self.PROMPT.format(
                job=job_name, n=len(competencies), reason_score=REASON_SCORE, duties=text,
                competencies=competency_lines(competencies)))
        except Exception as e:
            logger.warning("[직업공통능력] %s LLM 실패 → 다음에 다시 (%s)", job_name, e)
            record_failure("competency", f"직업 {job_name}", e)
            return []
        scores = _parse_scores(result.get("items"), {c.code for c in competencies})
        if not scores:
            record_failure("competency", f"직업 {job_name}", "LLM 답에 쓸 수 있는 점수가 없음")
            return []
        got = {s.code for s in scores}
        scores += [CompetencyScore(c.code, 0.0) for c in competencies if c.code not in got]
        logger.info("[직업공통능력] %s → 상위 %s", job_name, ", ".join(f"{s.code}:{s.score:.2f}" for s in scores[:3]))
        return scores
