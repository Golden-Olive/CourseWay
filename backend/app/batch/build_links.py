"""배치 실행 진입점: 직무마다 로드맵 데이터를 미리 만들어 둠

backend 폴더에서 실행:
    python -m app.batch.build_links                    # 전체 직무
    python -m app.batch.build_links --job 백엔드 개발자  # 직무 1개

이미 분석된 직무·과목은 건너뛰므로 여러 번 실행해도 됨
"""
import argparse
import logging

from app.crag.config import CRAGConfig
from app.crag.interfaces import LLM
from app.crag.llm import OpenAILLM
from app.crag.run import build_pipeline
from app.server.repositories.roadmap_repository import RoadmapRepository

from .course_finder import FallbackCourseFinder, GraphCourseFinder, LLMCourseFinder
from .course_linker import CourseLinker
from .job_builder import JobRoadmapBuilder
from .link_extractor import LLMLinkExtractor

logger = logging.getLogger(__name__)


# ======================================================================
# 조립 (Composition Root)
#   - 실제 구현체를 만들어서 JobRoadmapBuilder에 넣어주는 유일한 곳
#   - 배치(이 파일)와 서버의 실시간 분석이 둘 다 이 함수를 사용
#   - LLM 객체 하나를 [A] LLM 후보 찾기, CRAG, 레코드 변환이 같이 씀
# ======================================================================
def build_job_builder(
    repo: RoadmapRepository, config: CRAGConfig = CRAGConfig(), llm: LLM | None = None
) -> JobRoadmapBuilder:
    llm = llm or OpenAILLM(model=config.llm_model)
    jobs = repo.list_jobs()
    return JobRoadmapBuilder(
        repo=repo,
        finder=FallbackCourseFinder(GraphCourseFinder(repo), LLMCourseFinder(llm, repo)),
        linker=CourseLinker(
            collector=build_pipeline(config, llm=llm),
            extractor=LLMLinkExtractor(
                llm=llm,
                jobs=jobs,
                job_units={j.id: repo.list_job_units(j.id) for j in jobs},
                min_relevance=config.lower,
            ),
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="직무별 로드맵 데이터 미리 만들기")
    parser.add_argument("--job", help="직무 1개만 (예: 백엔드 개발자)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    from app.server.api.deps import get_repository   # 서버와 같은 저장소 사용 (순환 import 방지로 여기서 import)

    repo = get_repository()
    jobs = repo.list_jobs()
    if args.job:
        jobs = [j for j in jobs if j.name == args.job]
        if not jobs:
            logger.warning("직무를 찾을 수 없습니다: %s", args.job)
            return

    builder = build_job_builder(repo)
    reports = [builder.ensure(job) for job in jobs]
    logger.info("=== 전체 결과 ===")
    for r in reports:
        state = "이미 있음" if r.cached else ("완료" if r.done else "일부 실패")
        logger.info("  %s: %s (새로 분석 %d, 재사용 %d, 실패 %d)",
                    r.job, state, len(r.processed), len(r.reused), len(r.failed))


if __name__ == "__main__":
    main()
