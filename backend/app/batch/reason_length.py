"""추천 이유 글자 수 맞추기 (UI 요청: 트랙 세트 이유·직업 추천 이유 모두 65~80자)

- 글자 수 = 공백·문장부호 포함, 앞뒤 공백 뺀 길이 (파이썬 len)
- 순서: LLM에게 65~80자로 쓰라고 함 → 범위 밖이면 그 문장만 한 번 더 고쳐 달라고 함 (LLM 1번 더)
        → 그래도 밖이면 코드가 근거로 만든 문장(fit_sentence로 길이를 맞춤)을 씀
- ComboExplainer(직업 → 트랙 세트 이유), TrackJobExplainer(트랙 세트 → 직업 이유)가 같이 씀
"""
import logging

logger = logging.getLogger(__name__)

MIN_LEN, MAX_LEN = 65, 80
RULE_TEXT = f"공백 포함 {MIN_LEN}~{MAX_LEN}자"     # 프롬프트에 넣는 규칙 글

# 코드가 만든 문장이 짧을 때 뒤에 붙이는 말 (근거에 없는 과목·직무 이름은 안 넣음)
#   길이가 다른 말을 여러 개 둬서 (11~31자) 어떤 길이의 문장도 65~80자에 맞출 수 있게 함
PADS = ("", " 학년 순서대로 이어서 들으면 직무 준비에 도움이 돼요.", " 관련 과목을 차근차근 이어서 들을 수 있어요.",
        " 이 과목들을 중심으로 로드맵을 짜 보세요.", " 이어서 들으면 직무 준비에 도움이 돼요.", " 직무 준비에 도움이 돼요.",
        " 차근차근 들어 보세요.", " 함께 들어 보세요.")

FIX_PROMPT = (
    "아래 문장들을 뜻과 과목·직무·트랙 이름은 그대로 두고 {rule}로 고쳐라. 해요체, 문장 1~2개.\n"
    "글자 수는 공백과 문장부호를 포함해서 센다. 괄호 안은 지금 글자 수.\n\n"
    "{items}\n\n"
    '형식: {{"items": [{{"no": 1, "reason": "..."}}]}}'
)


def length(text: str) -> int:
    return len((text or "").strip())


def fits(text: str) -> bool:
    return MIN_LEN <= length(text) <= MAX_LEN


def fit_sentence(variants: list[str]) -> str:
    """근거로 만든 문장 후보(자세한 것부터) 중 65~80자에 맞는 것. 짧으면 뒤에 말을 붙이고, 그래도 안 되면 자름"""
    for v in variants:
        for pad in PADS:
            text = (v + pad).strip()
            if fits(text):
                return text
    shortest = min(variants, key=length).strip()
    if length(shortest) > MAX_LEN:
        return shortest[:MAX_LEN - 1].rstrip(" ,·(") + "…"
    text = shortest
    for pad in PADS[1:]:
        if length(text) >= MIN_LEN:
            break
        text = (text + pad).strip()
    return text if length(text) <= MAX_LEN else text[:MAX_LEN - 1].rstrip(" ,·(") + "…"


def fix_with_llm(llm, texts: dict[int, str], label: str) -> dict[int, str]:
    """범위 밖 문장만 LLM에게 한 번 더 (no → 고친 문장). 실패하면 빈 dict"""
    if llm is None or not texts:
        return {}
    items = "\n".join(f"[{no}] ({length(t)}자) {t.strip()}" for no, t in texts.items())
    try:
        result = llm.chat_json(FIX_PROMPT.format(rule=RULE_TEXT, items=items))
    except Exception as e:
        logger.warning("    [%s] 글자 수 고치기 LLM 실패 → 코드 문장으로 (%s)", label, e)
        return {}
    out = {}
    for item in result.get("items") or []:
        try:
            out[int(item.get("no"))] = str(item.get("reason") or "")
        except (TypeError, ValueError, AttributeError):
            continue
    return out


def settle(llm, reasons: dict[int, str], count: int, label: str) -> dict[int, str]:
    """1번째 답(reasons) → 범위 밖인 것만 한 번 고침 → 범위 안인 것만 돌려줌 (나머지는 부르는 쪽이 코드 문장)"""
    wrong = {no: t for no, t in reasons.items() if 1 <= no <= count and t.strip() and not fits(t)}
    if wrong:
        logger.info("    [%s] 글자 수가 %d~%d자 밖인 이유 %d개 → 한 번 더 고침", label, MIN_LEN, MAX_LEN, len(wrong))
        for no, t in fix_with_llm(llm, wrong, label).items():
            if no in wrong:
                reasons[no] = t
    return {no: t.strip() for no, t in reasons.items() if fits(t)}
