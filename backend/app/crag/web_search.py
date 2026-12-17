"""웹 검색기 (DuckDuckGo, API 키 불필요)"""
import logging

from ddgs import DDGS

from .models import Document, Source

logger = logging.getLogger(__name__)


# ======================================================================
# DuckDuckGoRetriever (interfaces.Retriever 구현)
#   - 검색어로 웹 검색해서 Document 목록으로 반환
#   - 네트워크 오류나 결과 없음이면 경고 로그만 남기고 빈 목록 반환
# ======================================================================
class DuckDuckGoRetriever:
    def __init__(self, max_results: int = 5):
        self._max_results = max_results

    def retrieve(self, query: str) -> list[Document]:
        try:
            results = DDGS().text(query, max_results=self._max_results)
        except Exception as e:
            logger.warning("웹 검색 실패: %s", e)
            return []
        return [
            Document(
                source=Source.WEB,
                content=f"{r.get('title', '')}: {r.get('body', '')}",
                url=r.get("href", ""),
            )
            for r in results
        ]
