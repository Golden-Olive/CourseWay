"""의존성 조립 (API가 쓸 구현체를 정하는 유일한 곳)

- DB 연결할 때는 get_repository만 바꾸면 됨
    return DBRoadmapRepository(...)
- CRAG 파이프라인은 /crag API가 처음 호출될 때 만들어짐
  (그래서 OpenAI 키가 없어도 서버는 켜지고, 로드맵 API는 동작함)
- 실시간 분석기(RoadmapBuildService)도 처음 분석할 때 실제 분석기를 만듦
"""
from functools import lru_cache

from fastapi import Depends, HTTPException

from ...crag.pipeline import CRAGPipeline
from ...crag.run import build_pipeline
from ..repositories.roadmap_repository import RoadmapRepository, SampleRoadmapRepository
from ..services.build_service import RoadmapBuildService
from ..services.roadmap_service import RoadmapService


@lru_cache
def get_repository() -> RoadmapRepository:
    return SampleRoadmapRepository()


def get_service(repo: RoadmapRepository = Depends(get_repository)) -> RoadmapService:
    return RoadmapService(repo)


@lru_cache
def _build_crag_pipeline() -> CRAGPipeline:
    return build_pipeline()


def get_crag_pipeline() -> CRAGPipeline:
    try:
        return _build_crag_pipeline()
    except RuntimeError as e:          # 예: .env에 LLM_API_KEY가 없음
        raise HTTPException(status_code=503, detail=str(e))


_build_service: RoadmapBuildService | None = None


def get_build_service(repo: RoadmapRepository = Depends(get_repository)) -> RoadmapBuildService:
    global _build_service
    if _build_service is None:                          # 서버 전체에서 1개만 (분석 중 상태 공유)
        from ...batch.build_links import build_job_builder   # 배치와 같은 조립 함수 사용
        _build_service = RoadmapBuildService(repo, builder_factory=lambda: build_job_builder(repo))
    return _build_service
