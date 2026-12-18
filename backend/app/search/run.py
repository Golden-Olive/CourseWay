"""터미널에서 검색 테스트 (서버 없이)

backend 폴더에서 실행:
    python -m app.search.run "웹 개발자 2학년 때 뭐 들어?"
인자 없이 실행하면 질문을 계속 입력받음 (이어 묻기 가능, 빈 줄이면 끝)
- 서버 /search API와 같은 조립(deps._build_search_service)을 씀 → DB, OpenAI 키 필요
"""
import json
import logging
import sys
from dataclasses import asdict

from app.server.api.deps import _build_search_service

from .models import SearchContext


def _print(result) -> None:
    print(f"\n[{result.route.value}] {result.answer}")
    for card in result.cards:
        print(f"  카드 {card.type}: {json.dumps(card.data, ensure_ascii=False)[:300]}")
    for i, s in enumerate(result.sources, 1):
        print(f"  [{i}] {s.kind} {s.title} {s.url}")
    print(f"  이어서 물어보기: {result.follow_ups}")
    print(f"  걸린 시간(ms): {result.timings}\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    service = _build_search_service()
    if sys.argv[1:]:
        _print(service.ask(" ".join(sys.argv[1:])))
    else:
        context = SearchContext()
        while question := input("질문: ").strip():
            result = service.ask(question, context)
            _print(result)
            context = result.context
            print(f"  이어받는 값: { {k: v for k, v in asdict(context).items() if v} }")
