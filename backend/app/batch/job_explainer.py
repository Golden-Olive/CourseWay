"""트랙 선택 → 직업 추천 이유 쓰기 (LLM, 직업 BATCH개마다 1번)

- ComboExplainer(직업 선택 → 트랙 세트 이유)와 같은 방식, 방향만 반대
- 근거(TrackJobFinder가 남긴 것: 고른 트랙의 과목, 이수구분, 그 과목이 기여하는 직무)만 LLM에게 넘김
- 근거에 없는 과목·직무 이름은 쓰지 말라고 막음
- LLM이 실패하거나 빈 답을 주면 코드가 근거로 짧은 문장을 만듦 (reason_by = "rule") → 설명이 비는 일 없음
- 글자 수: 65~80자 (UI 요청, reason_length.py) — 밖이면 LLM에게 한 번 더 고쳐 달라고 하고, 그래도 밖이면 코드 문장
"""
import logging

from app.crag.interfaces import LLM
from app.domain.track_combo import JobMatch

from .reason_length import RULE_TEXT, fit_sentence, settle

logger = logging.getLogger(__name__)

BATCH = 8               # LLM 1번에 설명할 직업 수
EVIDENCE_PER_JOB = 8    # 직업마다 LLM에게 넘기는 근거 수 (점수 높은 순)
TOP_NAMES = 3           # 코드가 만드는 문장에 넣는 과목 수


class TrackJobExplainer:
    PROMPT = (
        '한성대학교 학생이 "{tracks}"을(를) 이수할 때, 아래 직업을 추천한 이유를 설명한다.\n'
        "- 아래 근거만 사용할 것. 근거에 없는 과목·직무·직업 이름은 쓰지 말 것\n"
        "- 직업마다 {rule}(문장 1~2개), 해요체. 고른 트랙의 어떤 과목이 그 직업의 어떤 직무에 쓰이는지 중심으로\n"
        "- 순위가 높은 직업일수록 고른 트랙 과목과 더 많이 이어져 있다는 뜻\n\n"
        "{items}\n\n"
        '형식: {{"items": [{{"no": 1, "reason": "..."}}]}}'
    )

    def __init__(self, llm: LLM | None):
        self._llm = llm

    def explain(self, track_names: list[str], matches: list[JobMatch]) -> None:
        """직업마다 reason, reason_by를 채움"""
        for start in range(0, len(matches), BATCH):
            part = matches[start:start + BATCH]
            reasons = settle(self._llm, self._ask(track_names, part), len(part), "직업 추천")
            for no, m in enumerate(part, 1):
                text = (reasons.get(no) or "").strip()
                m.reason, m.reason_by = (text, "llm") if text else (self.rule_reason(track_names, m), "rule")

    def _ask(self, track_names: list[str], matches: list[JobMatch]) -> dict[int, str]:
        if self._llm is None:
            return {}
        try:
            result = self._llm.chat_json(self.PROMPT.format(
                tracks=" + ".join(track_names), rule=RULE_TEXT,
                items="\n\n".join(self._item(no, m) for no, m in enumerate(matches, 1))))
        except Exception as e:
            logger.warning("    [직업 추천] 설명 LLM 실패 → 근거로 짧게 씀 (%s)", e)
            return {}
        out = {}
        for item in result.get("items") or []:
            try:
                out[int(item.get("no"))] = str(item.get("reason") or "")
            except (TypeError, ValueError, AttributeError):
                continue
        return out

    @staticmethod
    def _item(no: int, m: JobMatch) -> str:
        lines = [f"[{no}] {m.job_name} (순위 {m.rank}, 점수 {m.score:.2f})"]
        for e in m.evidence[:EVIDENCE_PER_JOB]:
            duties = f", 직무: {', '.join(e.duties)}" if e.duties else ""
            lines.append(f"- {e.track_name}: {e.course_name} ({e.isu_type or '이수구분 없음'}{duties})")
        return "\n".join(lines)

    @staticmethod
    def rule_reason(track_names: list[str], m: JobMatch) -> str:
        """근거로 만든 문장 (65~80자에 맞춤: 과목·직무 이름 수를 줄이거나 뒤에 말을 붙임)"""
        tracks = " + ".join(track_names)
        names = list(dict.fromkeys(e.course_name for e in m.evidence))
        duties = list(dict.fromkeys(d for e in m.evidence for d in e.duties))
        variants = []
        for k in range(min(TOP_NAMES, len(names)), 0, -1):
            top = ", ".join(names[:k]) + (" 등" if len(names) > k else "")
            for j in range(min(TOP_NAMES, len(duties)), -1, -1):
                where = f"{m.job_name}의 {', '.join(duties[:j])} 직무에" if j else f"{m.job_name}에"
                variants.append(f"{tracks}의 과목 {len(names)}개({top})가 {where} 쓰여서 추천했어요.")
        variants.append(f"{tracks}의 과목 {len(names)}개가 {m.job_name}에 쓰여서 추천했어요.")
        return fit_sentence(variants)
