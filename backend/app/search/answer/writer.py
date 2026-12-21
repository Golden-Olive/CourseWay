"""답변 쓰기 (LLM 1번)
- DB 결과: 사실만 써서 2~3문장, 카드와 함께 보이므로 과목을 다 나열하지 않음
- 근거 결과(CRAG, 웹): 근거만 써서 답함 (화면에 출처 번호를 보여 주지 않으므로 [1] 같은 번호는 쓰지 않음)
  근거로 답할 수 없으면 NO_ANSWER로 시작하는 답 → service.py가 AI 일반 지식으로 한 번 더 답함
- AI 일반 지식(general): 학교 자료 없이 일반 지식으로 답함, 앞에 GENERAL_NOTICE를 코드가 붙임
  (한성대 과목·학기·규정은 지어내지 말라고 프롬프트에서 막음)
검사는 guard.py (코드)
- DB 결과: 답변에 나온 과목 이름이 사실에 없는 과목이면 → 정해 둔 답(fallback_answer)으로 바꿈
  (분야 이름처럼 쓰인 일반 단어 — 다른 과목 이름의 일부 — 와 질문에 나온 말은 검사에서 뺌)
- 근거 결과: LLM이 그래도 [1] 같은 번호를 붙이면 전부 지움
- 강조(highlights)
  - DB 결과: LLM이 고르지 않고, 답변에 나온 트랙·직업·과목 이름을 코드가 전부 강조 (몇 개만 굵게 되는 일 없게)
  - 근거 결과: LLM이 고른 핵심 단어 중 답변에 그대로 나온 것만 (최대 3개)
"""
import logging
from collections.abc import Callable

from app.crag.interfaces import LLM

from ..models import HandlerResult, SearchQuery
from .guard import names_in, pick_follow_ups, strip_citations, unknown_courses

logger = logging.getLogger(__name__)


NO_ANSWER = "확인된 정보가 없어요"
GENERAL_NOTICE = "학교 자료에서는 찾지 못해 일반적인 내용으로 안내해요."


class AnswerWriter:

    DB_PROMPT = (
        "한성대학교 수강·진로 도우미로서 질문에 답한다.\n"
        "- 아래 사실만 사용할 것. 사실에 없는 과목·트랙·직업 이름은 절대 쓰지 말 것\n"
        "- 2~3문장, 해요체. 화면에 카드가 함께 보이니 과목을 전부 나열하지 말고 방향과 핵심 과목만\n"
        "- follow_ups: 이어서 물어볼 만한 짧은 질문 2개 (20자 이내)\n\n"
        "질문: {question}\n사실:\n{facts}\n\n"
        '형식: {{"answer": "...", "follow_ups": ["...", "..."]}}'
    )
    EVIDENCE_PROMPT = (
        "한성대학교 수강·진로 도우미로서 질문에 답한다.\n"
        "- 아래 근거만 사용할 것. 근거 번호([1] 등)나 출처 표시는 답변에 쓰지 말 것\n"
        "- 근거로 답할 수 없으면 '" + NO_ANSWER + "'라고만 쓸 것 (지어내지 말 것)\n"
        "- 3~5문장, 해요체\n"
        "- highlights: 답변에서 강조할 핵심 단어 (답변에 그대로 나온 것만, 최대 3개)\n"
        "- follow_ups: 이어서 물어볼 만한 짧은 질문 2개 (20자 이내)\n\n"
        "질문: {question}\n근거:\n{facts}\n\n"
        '형식: {{"answer": "...", "highlights": ["..."], "follow_ups": ["...", "..."]}}'
    )

    GENERAL_PROMPT = (
        "한성대학교 수강·진로 도우미로서 질문에 답한다. 학교 자료와 웹에서 근거를 찾지 못해 일반 지식으로 답하는 상황이다.\n"
        "- 널리 알려진 일반적인 내용만 쓸 것. 확실하지 않은 것은 쓰지 말 것\n"
        "- 한성대학교의 특정 과목명, 개설 학년·학기, 학점, 학교 규정, 연락처는 절대 지어내지 말 것\n"
        "  (자료구조, 데이터베이스처럼 일반적인 공부 분야 이름은 괜찮음)\n"
        "- 학교 제도 질문이면 일반적인 절차만 말하고, 정확한 내용은 학교 홈페이지나 학과 사무실에서 확인하라고 안내할 것\n"
        "- 3~5문장, 해요체. '학교 자료에 없다'는 말은 쓰지 말 것 (앞에 따로 붙임)\n"
        "- highlights: 답변에서 강조할 핵심 단어 (답변에 그대로 나온 것만, 최대 3개)\n"
        "- follow_ups: 이어서 물어볼 만한 짧은 질문 2개 (20자 이내)\n\n"
        "질문: {question}\n\n"
        '형식: {{"answer": "...", "highlights": ["..."], "follow_ups": ["...", "..."]}}'
    )

    # course_names: 전체 과목 이름을 돌려주는 함수 (처음 쓸 때 한 번만 부름, 못 읽으면 과목 이름 검사 없이 진행)
    def __init__(self, llm: LLM, course_names: Callable[[], set[str]] | None = None):
        self._llm = llm
        self._course_names_fn = course_names
        self._course_names: set[str] | None = None

    def write(self, query: SearchQuery, result: HandlerResult) -> tuple[str, list[str], list[str]]:
        """(답변, 강조할 이름, 이어서 물어보기)"""
        if result.fixed_answer is not None:
            return result.fixed_answer, [], result.follow_ups[:3]
        prompt = self.GENERAL_PROMPT if result.general else self.EVIDENCE_PROMPT if result.evidence else self.DB_PROMPT
        try:
            r = self._llm.chat_json(prompt.format(question=query.question, facts=result.facts))
        except Exception as e:
            logger.warning("    [검색] 답변 쓰기 실패 → 정해 둔 답 (%s)", e)
            r = {}
        answer = str(r.get("answer") or "").strip()

        if not answer:
            answer = result.fallback_answer
        elif result.general:
            answer = f"{GENERAL_NOTICE} {strip_citations(answer)}"
        elif result.evidence:
            answer = strip_citations(answer)
        else:
            bad = unknown_courses(answer, result.allowed_names, self._all_course_names(), query.question)
            if bad:
                logger.warning("    [검색] 사실에 없는 과목이 답변에 나옴 %s → 정해 둔 답", bad)
                answer = result.fallback_answer

        if result.evidence or result.general:
            highlights = []
            for h in r.get("highlights") or []:
                h = str(h).strip()
                if h and h in answer and h not in highlights:
                    highlights.append(h)
            highlights = highlights[:3]
        else:
            highlights = names_in(answer, result.allowed_names)
        return answer, highlights, pick_follow_ups(result.follow_ups, r.get("follow_ups"))

    @staticmethod
    def no_answer(result: HandlerResult, answer: str) -> bool:
        """근거는 찾았지만 근거로 답하지 못한 경우 (근거가 질문과 거리가 멀 때)"""
        return result.evidence and answer.startswith(NO_ANSWER)

    def _all_course_names(self) -> set[str]:
        if self._course_names is None:
            try:
                self._course_names = set(self._course_names_fn()) if self._course_names_fn else set()
            except Exception as e:
                logger.warning("    [검색] 과목 이름 목록을 못 읽음 → 과목 이름 검사 없이 진행 (%s)", e)
                self._course_names = set()
        return self._course_names
