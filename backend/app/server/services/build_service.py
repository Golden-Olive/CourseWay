"""실시간 분석 관리: DB에 없는 직업을 선택하면 뒤에서 분석을 돌리고 상태를 알려줌

상태
- ready       : 분석 끝남 → 로드맵 바로 반환
- processing  : 지금 분석 중 → 화면은 "분석 중" 표시
- failed      : 마지막 분석이 실패함 (다시 요청하면 다시 시도)
                오류 없이 끝났는데 저장된 결과(트랙 세트)가 없어도 실패 (예: 직무를 0개 찾음)
                → not_started로 남으면 화면이 분석 끝을 못 알아채고 계속 기다림
- not_started : 아직 분석 요청이 없었음
"""
import logging
import threading
from collections.abc import Callable

from app.domain.models import Job
from app.repositories.roadmap_repository import RoadmapRepository

logger = logging.getLogger(__name__)
NO_RESULT = "이 직업과 이어지는 직무·트랙을 찾지 못했습니다 (지식그래프에 이 직업 정보가 없을 수 있음)"


class RoadmapBuildService:
    # ==================================================================
    # builder_factory: 실제 분석기(JobRoadmapBuilder)를 만드는 함수
    #   - 처음 분석할 때 한 번만 만듦 (OpenAI 키가 없어도 서버는 켜지게)
    # ==================================================================
    def __init__(self, repo: RoadmapRepository, builder_factory: Callable):
        self._repo = repo
        self._factory = builder_factory
        self._builder = None
        self._running: set[str] = set()
        self._errors: dict[str, str] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 현재 상태
    # ------------------------------------------------------------------
    def status(self, job: Job) -> str:
        if self._repo.is_job_processed(job.id):
            return "ready"
        if job.id in self._running:
            return "processing"
        if job.id in self._errors:
            return "failed"
        return "not_started"

    def error(self, job: Job) -> str | None:
        return self._errors.get(job.id)

    # ------------------------------------------------------------------
    # 분석 시작 요청
    #   - 이미 분석 중이면 False (같은 직업을 두 번 돌리지 않음)
    #   - 시작할 수 있으면 True → 호출한 쪽이 run을 뒤에서 실행
    # ------------------------------------------------------------------
    def try_start(self, job: Job) -> bool:
        with self._lock:
            if job.id in self._running or self._repo.is_job_processed(job.id):
                return False
            self._running.add(job.id)
            self._errors.pop(job.id, None)
        logger.info("[실시간 분석] %s 시작", job.name)
        return True

    # ------------------------------------------------------------------
    # 실제 분석 (뒤에서 실행됨)
    # ------------------------------------------------------------------
    def run(self, job: Job) -> None:
        try:
            if self._builder is None:
                self._builder = self._factory()
            report = self._builder.ensure(job)
            if not report.done:
                self._errors[job.id] = f"실패한 과목: {', '.join(report.failed)}"
            elif not self._repo.is_job_processed(job.id):
                logger.warning("[실시간 분석] %s: 끝났지만 저장된 결과 없음 → 실패로 표시", job.name)
                self._errors[job.id] = NO_RESULT
        except Exception as e:
            logger.warning("[실시간 분석] %s 실패: %s", job.name, e)
            self._errors[job.id] = str(e)
        finally:
            with self._lock:
                self._running.discard(job.id)
            logger.info("[실시간 분석] %s 끝 (상태: %s)", job.name, self.status(job))
