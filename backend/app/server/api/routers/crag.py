"""CRAG 실행 API (서버 로그에서 단계별 진행을 확인하는 용도)"""
from fastapi import APIRouter, Depends, Query

from ....crag.pipeline import CRAGPipeline
from ..deps import get_crag_pipeline
from ..schemas.crag import CragResponse, EvidenceOut

router = APIRouter(prefix="/crag", tags=["crag"])


# ======================================================================
# GET /crag?question=백엔드 개발자
#   - CRAG를 1번 실행하고 판정, 근거, 답변을 반환
#   - 실행하는 동안 서버 터미널에 [1] ~ [4] 단계 로그가 출력됨
#   - OpenAI를 실제로 호출함 (요금 발생)
# ======================================================================
@router.get("", response_model=CragResponse)
def run_crag(
    question: str = Query(..., description="질문 (예: 백엔드 개발자)"),
    pipeline: CRAGPipeline = Depends(get_crag_pipeline),
):
    result = pipeline.run(question)
    return CragResponse(
        question=question,
        action=result.action.name,
        web_query=result.web_query,
        documents=[
            EvidenceOut(source=d.source.value, content=d.content, url=d.url, score=d.score)
            for d in result.documents
        ],
        answer=result.answer,
    )
