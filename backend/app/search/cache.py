"""같은 질문 답 저장 (Decorator): SearchService를 감싸서 같은 질문(+ 같은 이전 값)이면 바로 돌려줌
- 최근 size개만 둠 (오래된 것부터 버림)
- 못 찾은 답(route=none), 로드맵 만드는 중 답(roadmap_building 카드)은 저장하지 않음
- 끄려면 factory에서 cache_size=0
"""
import logging
import threading
from collections import OrderedDict
from dataclasses import asdict, replace

from .models import SearchAnswer, SearchContext
from .service import SearchService
from .understand.resolver import name_key

logger = logging.getLogger(__name__)


class CachedSearchService:
    def __init__(self, inner: SearchService, size: int = 200):
        self._inner = inner
        self._size = size
        self._cache: OrderedDict[tuple, SearchAnswer] = OrderedDict()
        self._lock = threading.Lock()   # 서버는 요청을 여러 스레드에서 동시에 처리함

    def ask(self, question: str, context: SearchContext | None = None) -> SearchAnswer:
        context = context or SearchContext()
        key = (name_key(question), tuple(asdict(context).values()))
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                logger.info("[검색] 저장해 둔 답 사용: %s", question)
                return replace(self._cache[key], timings={"cache": 0})
        answer = self._inner.ask(question, context)     # LLM 호출은 잠금 밖에서 (다른 질문을 막지 않게)
        if self._size > 0 and SearchService.cacheable(answer):
            with self._lock:
                self._cache[key] = answer
                if len(self._cache) > self._size:
                    self._cache.popitem(last=False)
        return answer
