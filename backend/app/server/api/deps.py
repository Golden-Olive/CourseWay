"""의존성 조립 (API가 쓸 구현체를 정하는 유일한 곳)

- 저장소는 app/repositories/roadmap_repository.py의 create_roadmap_repository에서 받음
  (DB 저장소가 아직 없으면 로드맵 API는 503)
- CRAG 파이프라인은 /crag API가 처음 호출될 때 만들어짐
  (그래서 OpenAI 키가 없어도 서버는 켜지고, 로드맵 API는 동작함)
- 실시간 분석기(RoadmapBuildService)도 처음 분석할 때 실제 분석기를 만듦
"""
from functools import lru_cache

from fastapi import Depends, HTTPException

from ...crag.pipeline import CRAGPipeline
from ...crag.run import build_pipeline
from app.repositories.roadmap_repository import RoadmapRepository, create_roadmap_repository
from ..services.build_service import RoadmapBuildService
from ..services.roadmap_service import RoadmapService


@lru_cache
def _repository() -> RoadmapRepository:
    return create_roadmap_repository()


def get_repository() -> RoadmapRepository:
    try:
        return _repository()
    except RuntimeError as e:          # 예: DB 저장소가 아직 연결되지 않음
        raise HTTPException(status_code=503, detail=str(e))


def get_service(repo: RoadmapRepository = Depends(get_repository)) -> RoadmapService:
    return RoadmapService(repo)


@lru_cache
def _build_crag_pipeline() -> CRAGPipeline:
    return build_pipeline()


def get_crag_pipeline() -> CRAGPipeline:
    try:
        return _build_crag_pipeline()
    except RuntimeError as e:          # 예: backend/.env에 OPENAI_API_KEY가 없음
        raise HTTPException(status_code=503, detail=str(e))


# ======================================================================
# 실시간 분석기
#   - 저장소 하나당 1개만 만듦 (lru_cache) → 서버 전체가 "분석 중" 상태를 공유
#   - 실제 분석기는 배치와 같은 조립 함수(build_job_builder)로 만듦
# ======================================================================
@lru_cache
def _build_service_for(repo: RoadmapRepository) -> RoadmapBuildService:
    from ...batch.base_data import BaseDataWriter
    from ...batch.course_summarizer import CourseSummarizer
    from ...batch.build_links import build_job_builder   # 순환 import 방지로 여기서 import
    return RoadmapBuildService(repo, builder_factory=lambda: build_job_builder(repo, base_data=BaseDataWriter(summarizer=CourseSummarizer())))


def get_build_service(repo: RoadmapRepository = Depends(get_repository)) -> RoadmapBuildService:
    return _build_service_for(repo)
