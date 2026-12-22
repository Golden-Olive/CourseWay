"""검색 서비스 (Facade): API는 ask(질문, 이전 값) 하나만 알면 됨

흐름
1. 질문 이해 (LLM 1번)  : 종류 + 질문에 직접 나온 직업·학년·학기·트랙·과목·직무만 뽑음      → understand/intent.py
   과목 이름이 글자 그대로 있는데 개념 질문으로 분류되면 과목 질문으로 고침 (코드)          → understand/course_hint.py
   이전 대화 값 이어받기는 코드 규칙으로 정함 (이름이 직접 나오면 앞 값을 버림)           → understand/context.py
   종류 확인: LLM과 동시에 임베딩 분류를 돌려, 둘이 다르고 임베딩도 확신하면 LLM이 둘 중 하나를 고름 → understand/intent_check.py
2. 종류별 처리          : 순서표대로 시도, 못 찾으면 다음 (DB → CRAG(지식그래프 → 웹) → AI 일반 지식) → routing.py, handlers/
3. 답변 쓰기 (LLM 1번)  : 설명 문장 + 강조 + 이어서 물어보기, 지어내기 검사                  → answer/
   근거(지식그래프·웹)는 찾았지만 근거로 답하지 못하면 AI 일반 지식으로 한 번 더 씀 (LLM 1번 추가) → handlers/general.py
- 조립은 factory.py, 같은 질문 캐시는 cache.py (이 파일은 흐름만)
"""
import logging
import time
from dataclasses import asdict

from .answer.writer import AnswerWriter
from .handlers import Handler
from .models import Route, SearchAnswer, SearchContext
from .routing import EXAMPLES, HandlerRouter
from .understand.context import carry_over
from .understand.course_hint import correct_intent
from .understand.entity_search import EntityResolver
from .understand.intent import IntentParser
from .understand.intent_check import IntentChecker

logger = logging.getLogger(__name__)


class SearchService:
    def __init__(self, parser: IntentParser, router: HandlerRouter, writer: AnswerWriter,
                 courses: EntityResolver | None = None, checker: IntentChecker | None = None,
                 general: Handler | None = None):
        self._parser = parser
        self._general = general
        self._courses = courses
        self._checker = checker
        self._router = router
        self._writer = writer

    def ask(self, question: str, context: SearchContext | None = None) -> SearchAnswer:
        context = context or SearchContext()
        timings: dict[str, int] = {}
        start = time.perf_counter()

        def lap(name: str) -> None:
            nonlocal start
            now = time.perf_counter()
            timings[name] = int((now - start) * 1000)
            start = now

        logger.info("[검색] 질문: %s (이전 값 %s)", question, {k: v for k, v in asdict(context).items() if v})
        pending = self._checker.start(question) if self._checker else None   # 임베딩 분류는 LLM과 동시에
        query = self._parser.parse(question, context)
        if self._courses is not None:
            query = correct_intent(query, self._courses)      # 과목 이름이 그대로 있으면 과목 질문으로
        query, inherited = carry_over(query, context)      # 앞 질문 값 이어받기는 코드가 정함
        if pending is not None:
            query = self._checker.check(query, pending)       # LLM과 임베딩 분류가 다를 때만 다시 판단
        lap("intent")
        logger.info("    [1] 질문 이해: %s (이어받음 %s)", {k: v for k, v in asdict(query).items() if v and k != "question"}, inherited)

        result = self._router.find(query)
        lap("find")
        logger.info("    [2] 찾은 곳: %s", result.route.value)

        answer, highlights, follow_ups = self._writer.write(query, result)
        if self._general is not None and self._writer.no_answer(result, answer):
            logger.info("    [3] 근거로 답하지 못함 → AI 일반 지식으로 다시 씀")
            result = self._general.handle(query)
            answer, highlights, follow_ups = self._writer.write(query, result)
        lap("write")
        logger.info("    [3] 답변: %s (%s)", answer[:80], timings)

        new_context = SearchContext(intent=query.intent.value, job=query.job, year=query.year, term=query.term,
                                    track=query.track, course=query.course, duty=query.duty)
        for k, v in result.resolved.items():
            setattr(new_context, k, v)
        return SearchAnswer(answer, highlights, result.cards, follow_ups or EXAMPLES, result.sources,
                            result.route, new_context, timings, inherited)

    @staticmethod
    def cacheable(answer: SearchAnswer) -> bool:
        """저장해 둘 만한 답인지 (못 찾은 답, 로드맵 만드는 중 답은 저장 안 함)
        - 만드는 중 답을 저장하면 다 만든 뒤 같은 질문을 다시 물어도 또 "만드는 중"이 나옴"""
        return answer.route is not Route.NONE and not any(c.type == "roadmap_building" for c in answer.cards)
