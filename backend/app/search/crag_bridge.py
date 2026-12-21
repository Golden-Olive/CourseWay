"""검색과 CRAG를 잇는 곳 (app/crag를 import 하는 검색 쪽 유일한 문)

배치도 쓰는 app/crag 코드는 고치지 않고, 검색에 필요한 차이는 모두 여기서 덧붙임 (설계 원칙)
- 의존 방향 : search → crag (한 방향). crag·batch는 search를 모름 (tests/search_eval/check_offline.py가 검사)
- Adapter   : build_evidence_source()가 CRAG를 검색의 EvidenceSource(handlers/evidence.py가 정한 약속)로 맞춰 줌
- Template Method : SearchCRAGPipeline이 CRAGPipeline의 훅(rewrite_query)만 바꿈 → 웹 검색어 = 질문 그대로
- Decorator : QueryRetryRetriever(질문 그대로 → 결과 없으면 검색어를 바꿔 재시도), PageReadingRetriever(페이지 본문 읽기)가
              웹 검색기를 차례로 감쌈 (감싸는 쪽이라 검색기 코드는 그대로)
- 새 차이가 생기면 이 파일에만 추가 (배치 쪽을 건드릴 일이 없게)
"""
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from html import unescape

import httpx

from app.crag.config import CRAGConfig
from app.crag.evaluator import BatchRelevanceEvaluator
from app.crag.graph_retriever import GraphRetriever
from app.crag.interfaces import LLM, Retriever
from app.crag.models import Document
from app.crag.pipeline import CRAGPipeline
from app.repositories.graph_repository import GraphRepository

from .handlers.evidence import EvidenceSource

logger = logging.getLogger(__name__)

PAGE_TIMEOUT = 5.0           # 페이지 하나를 읽는 최대 시간(초)
PAGE_MAX_BYTES = 300_000     # 이보다 큰 페이지는 앞부분만 읽음
PAGE_CHARS = 1500            # 본문에서 근거로 쓰는 글자 수
_DROP = re.compile(r"<(script|style|noscript|nav|header|footer)\b.*?</\1>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")


class SearchCRAGPipeline(CRAGPipeline):
    """검색용 CRAG: 웹 검색어 = 사용자 질문 그대로"""

    def rewrite_query(self, question: str) -> str:
        return question


def _page_text(url: str) -> str:
    """페이지 본문을 글자만 뽑아 돌려줌 (HTML이 아니거나 실패하면 빈 글)"""
    try:
        r = httpx.get(url, timeout=PAGE_TIMEOUT, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return ""
        html = r.text[:PAGE_MAX_BYTES]
    except Exception as e:
        logger.info("    페이지 읽기 실패 %s (%s)", url, e)
        return ""
    text = unescape(_TAG.sub(" ", _DROP.sub(" ", html)))
    return re.sub(r"\s+", " ", text).strip()[:PAGE_CHARS]


_PUNCT = re.compile(r"[?？!！.,~]+")


def _query_variants(question: str) -> list[str]:
    """웹 검색어 후보 (앞에서부터 시도): 질문 그대로 → 문장부호 뺀 것 → 한성대학교를 붙인 것"""
    plain = re.sub(r"\s+", " ", _PUNCT.sub(" ", question)).strip()
    out = []
    for q in (question, plain, f"한성대학교 {plain}"):
        if q and q not in out:
            out.append(q)
    return out


class QueryRetryRetriever:
    """웹 검색기를 감싸서, 결과가 비면 검색어를 바꿔 다시 찾음 (질문 그대로 검색하면 결과가 비는 일이 있어서)"""

    def __init__(self, inner: Retriever):
        self._inner = inner

    def retrieve(self, query: str) -> list[Document]:
        for q in _query_variants(query):
            docs = self._inner.retrieve(q)
            if docs:
                if q != query:
                    logger.info("    웹 검색어를 바꿔 찾음: %s", q)
                return docs
            logger.info("    웹 검색 결과 없음: %s", q)
        return []


class PageReadingRetriever:
    """웹 검색기를 감싸서, 위에서부터 fetch_pages개 결과에 페이지 본문을 붙임 (읽기 실패하면 요약만)"""

    def __init__(self, inner: Retriever, fetch_pages: int = 3):
        self._inner = inner
        self._fetch_pages = fetch_pages

    def retrieve(self, query: str) -> list[Document]:
        docs = self._inner.retrieve(query)
        head = docs[: self._fetch_pages]
        if head:
            with ThreadPoolExecutor(max_workers=len(head)) as pool:
                pages = list(pool.map(lambda d: _page_text(d.url) if d.url else "", head))
            head = [replace(d, content=f"{d.content}\n본문: {page}") if page else d     # Document는 frozen → 새로 만듦
                    for d, page in zip(head, pages)]
        return head + docs[self._fetch_pages:]


def build_evidence_source(graph: GraphRepository, llm: LLM, web: Retriever, config: CRAGConfig) -> EvidenceSource:
    """검색용 CRAG를 만들어 EvidenceSource로 돌려줌 (검색 서버가 쓰는 유일한 조립 지점)
    - 웹 검색기는 본문까지 읽도록 감싸고, 검색어는 질문 그대로 쓰고, 근거 평가는 한 번에(Batch) 함"""
    return SearchCRAGPipeline(
        graph_retriever=GraphRetriever(graph, top_k=config.graph_top_k),
        web_retriever=PageReadingRetriever(QueryRetryRetriever(web)),
        evaluator=BatchRelevanceEvaluator(llm),
        llm=llm,
        config=config,
    )
