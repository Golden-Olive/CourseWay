"""검색 API"""
import re
from dataclasses import asdict

from fastapi import APIRouter, Depends

from app.search import CachedSearchService, SearchContext
from ..deps import get_search_service
from ..schemas.search import CardOut, SearchContextModel, SearchRequest, SearchResponse, SourceOut, TextPart

router = APIRouter(prefix="/search", tags=["search"])


# ======================================================================
# POST /search
#   - 요청: {"question": "웹 개발자 2학년 때 뭐 들어?", "context": 이전 응답의 context (없으면 생략)}
#   - 응답: 설명 문장, 카드, 이어서 물어보기, 출처, 다음에 넣을 context
#   - OpenAI를 실제로 호출함 (요금 발생, 같은 질문은 저장해 둔 답 사용)
# ======================================================================
@router.post("", response_model=SearchResponse)
def search(req: SearchRequest, service: CachedSearchService = Depends(get_search_service)):
    context = SearchContext(**req.context.model_dump()) if req.context else None
    result = service.ask(req.question.strip(), context)
    return SearchResponse(
        answer=result.answer,
        text=split_highlights(result.answer, result.highlights),
        highlights=result.highlights,
        cards=[CardOut(type=c.type, data=c.data) for c in result.cards],
        follow_ups=result.follow_ups,
        sources=[SourceOut(kind=s.kind, title=s.title, url=s.url) for s in result.sources],
        route=result.route.value,
        context=SearchContextModel(**asdict(result.context)),
        timings=result.timings,
        inherited=result.inherited,
    )


# ----------------------------------------------------------------------
# 답변을 강조 단어 기준으로 나누기
#   예: "웹 개발자라면 웹공학트랙을 ..." + ["웹공학트랙"]
#    → [{"t": "웹 개발자라면 "}, {"t": "웹공학트랙", "em": true}, {"t": "을 ..."}]
# ----------------------------------------------------------------------
def split_highlights(answer: str, highlights: list[str]) -> list[TextPart]:
    words = sorted({h for h in highlights if h}, key=len, reverse=True)
    if not words:
        return [TextPart(t=answer)] if answer else []
    parts = re.split("(" + "|".join(map(re.escape, words)) + ")", answer)
    return [TextPart(t=p, em=p in words) for p in parts if p]
