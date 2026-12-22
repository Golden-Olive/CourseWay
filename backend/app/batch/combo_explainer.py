"""트랙 조합 추천 이유 쓰기 (LLM, 조합 BATCH개마다 1번)

- 근거(TrackComboFinder가 남긴 것: 트랙에 들어 있는 직업 관련 과목, 이수구분, 뽑은 직무)만 LLM에게 넘김
- 근거에 없는 과목·직무 이름은 쓰지 말라고 막음
- LLM이 실패하거나 빈 답을 주면 코드가 근거로 짧은 문장을 만듦 (reason_by = "rule") → 설명이 비는 일 없음
- 글자 수: 65~80자 (UI 요청, reason_length.py) — 밖이면 LLM에게 한 번 더 고쳐 달라고 하고, 그래도 밖이면 코드 문장
"""
import logging

from app.crag.interfaces import LLM
from app.domain.track_combo import TrackCombo

from .reason_length import RULE_TEXT, fit_sentence, settle

logger = logging.getLogger(__name__)

BATCH = 8               # LLM 1번에 설명할 조합 수
EVIDENCE_PER_COMBO = 8  # 조합마다 LLM에게 넘기는 근거 수 (점수 높은 순)
TOP_NAMES = 3           # 코드가 만드는 문장에 넣는 과목 수


class ComboExplainer:
    PROMPT = (
        '한성대학교 학생이 "{job}" 직업을 목표로 할 때, 아래 전공 트랙 조합(트랙 2개)을 추천한 이유를 설명한다.\n'
        "- 아래 근거만 사용할 것. 근거에 없는 과목·직무·트랙 이름은 쓰지 말 것\n"
        "- 조합마다 {rule}(문장 1~2개), 해요체. 어떤 직무에 필요한 어떤 과목이 각 트랙에 들어 있는지 중심으로\n"
        "- 순위가 높은 조합일수록 직업 관련 과목이 더 많이 들어 있다는 뜻\n"
        "직업의 직무: {duties}\n\n"
        "{items}\n\n"
        '형식: {{"items": [{{"no": 1, "reason": "..."}}]}}'
    )

    def __init__(self, llm: LLM | None):
        self._llm = llm

    def explain(self, job_name: str, duty_names: list[str], combos: list[TrackCombo]) -> None:
        """조합마다 reason, reason_by를 채움"""
        for start in range(0, len(combos), BATCH):
            part = combos[start:start + BATCH]
            reasons = settle(self._llm, self._ask(job_name, duty_names, part), len(part), "트랙 조합")
            for no, c in enumerate(part, 1):
                text = (reasons.get(no) or "").strip()
                c.reason, c.reason_by = (text, "llm") if text else (self.rule_reason(c), "rule")

    def _ask(self, job_name: str, duty_names: list[str], combos: list[TrackCombo]) -> dict[int, str]:
        if self._llm is None:
            return {}
        try:
            result = self._llm.chat_json(self.PROMPT.format(
                job=job_name, duties=", ".join(duty_names) or "(없음)", rule=RULE_TEXT,
                items="\n\n".join(self._item(no, c) for no, c in enumerate(combos, 1))))
        except Exception as e:
            logger.warning("    [트랙 조합] 설명 LLM 실패 → 근거로 짧게 씀 (%s)", e)
            return {}
        out = {}
        for item in result.get("items") or []:
            try:
                out[int(item.get("no"))] = str(item.get("reason") or "")
            except (TypeError, ValueError, AttributeError):
                continue
        return out

    @staticmethod
    def _item(no: int, c: TrackCombo) -> str:
        lines = [f"[{no}] {' + '.join(c.track_names)} (순위 {c.rank}, 점수 {c.score:.2f})"]
        for e in c.evidence[:EVIDENCE_PER_COMBO]:
            duties = f", 직무: {', '.join(e.duties)}" if e.duties else ""
            lines.append(f"- {e.track_name}: {e.course_name} ({e.isu_type or '이수구분 없음'}, {e.how}{duties})")
        if not c.evidence:
            lines.append("- 직업 관련 과목은 없고, 과목을 많이 같이 가진 비슷한 트랙이라 짝지음")
        return "\n".join(lines)

    @staticmethod
    def rule_reason(c: TrackCombo) -> str:
        """근거로 만든 문장 (65~80자에 맞춤: 과목 이름 수를 줄이거나 뒤에 말을 붙임)"""
        tracks = " + ".join(c.track_names)
        names = list(dict.fromkeys(e.course_name for e in c.evidence))
        if not names:
            return fit_sentence([f"{tracks}은 직업 관련 과목이 들어 있는 트랙과 과목을 많이 같이 가진 조합이라 함께 추천했어요.",
                                 f"{tracks}은 직업 관련 과목이 있는 트랙과 과목을 많이 같이 가진 조합이에요."])
        variants = []
        for k in range(min(TOP_NAMES, len(names)), 0, -1):
            top = ", ".join(names[:k]) + (" 등" if len(names) > k else "")
            variants.append(f"{tracks}에 직업 관련 과목 {len(names)}개({top})가 들어 있어 추천했어요.")
        variants.append(f"{tracks}에 직업 관련 과목이 {len(names)}개 들어 있어 추천했어요.")
        return fit_sentence(variants)
