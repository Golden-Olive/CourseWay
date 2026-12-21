"""질문 종류 → 처리 순서 (Chain of Responsibility)

- 질문 종류마다 시도할 Handler 목록을 순서대로 둠
- 앞 Handler가 None(못 찾음)을 주거나 오류가 나면 다음 Handler로 넘김
- 끝까지 못 찾으면 "확인된 정보가 없어요"

순서표 (build_routes)
- DB 질문(학년 과목, 로드맵, 트랙, 과목, 직업 찾기, 직업 정보, 직무) : 그 Handler → CRAG → AI 일반 지식
- 개념·비교 질문 : CRAG (지식그래프 → 점수 낮으면 웹) → AI 일반 지식
- 학교 제도 질문 : 웹 검색 → AI 일반 지식
- AI 일반 지식(general)은 넣었을 때만 맨 끝에 붙음 (handlers/general.py)
"""
import logging

from .handlers import Handler
from .models import HandlerResult, Intent, Route, SearchQuery

logger = logging.getLogger(__name__)

NOT_FOUND = "확인된 정보가 없어요. 직업 이름이나 과목 이름을 넣어서 다시 물어봐 주세요."
EXAMPLES = ["웹 개발자 2학년 때 들을 과목", "게임 만들고 싶어"]


def build_routes(db: dict[Intent, Handler], knowledge: Handler, school: Handler,
                 general: Handler | None = None) -> dict[Intent, list[Handler]]:
    """질문 종류 → 시도할 Handler 순서 (앞에서 못 찾으면 다음)"""
    last = [general] if general is not None else []
    return {
        **{intent: [handler, knowledge, *last] for intent, handler in db.items()},
        Intent.KNOWLEDGE: [knowledge, *last],
        Intent.SCHOOL_INFO: [school, *last],
    }


class HandlerRouter:
    def __init__(self, routes: dict[Intent, list[Handler]]):
        self._routes = routes

    def find(self, query: SearchQuery) -> HandlerResult:
        for handler in self._routes.get(query.intent, []):
            name = type(handler).__name__
            try:
                result = handler.handle(query)
            except Exception as e:
                logger.warning("    [검색] %s 실패 → 다음 단계로 (%s)", name, e)
                continue
            if result is not None:
                logger.info("    [2] %s에서 찾음", name)
                return result
            logger.info("    [2] %s에서 못 찾음 → 다음 단계로", name)
        return HandlerResult(route=Route.NONE, fixed_answer=NOT_FOUND, follow_ups=EXAMPLES)
