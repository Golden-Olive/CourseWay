"""데이터 접근 계층 (Repository 패턴)

서비스와 배치는 RoadmapRepository 인터페이스만 알고, 실제 저장소는 모름
- 지금: SampleRoadmapRepository (JSON 파일)
- DB 연결할 때: 같은 메서드를 가진 DBRoadmapRepository를 만들고
  api/deps.py의 get_repository에서 바꿔 끼우면 됨 (서비스, 라우터, 배치는 수정 없음)
"""
import json
import logging
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

from ..domain.models import Course, CourseJobLink, Job


# ======================================================================
# 저장소 인터페이스
#   - 읽기 5개: 화면(API)이 사용
#   - 분석 기록 4개: 배치·실시간 분석이 사용
#       * "분석 끝남" 표시와 "연결 0개"는 다름 → 처리 여부를 따로 기록
# ======================================================================
class RoadmapRepository(Protocol):
    # ---------------- 읽기 ----------------
    def find_job(self, name: str) -> Job | None:
        """직무 이름으로 직무 1개 찾기 (없으면 None)"""

    def list_jobs(self) -> list[Job]:
        """전체 직무 목록"""

    def list_courses(self, semester: str | None = None) -> list[Course]:
        """과목 목록 (semester를 주면 그 학기만)"""

    def list_links(
        self, job_id: str | None = None, course_ids: list[str] | None = None
    ) -> list[CourseJobLink]:
        """과목-직무 연결 목록 (직무 기준 또는 과목 기준으로 필터)"""

    def list_job_units(self, job_id: str) -> list[str]:
        """직무가 요구하는 NCS 능력단위 이름 목록 (커버율 계산용)"""

    # ---------------- 분석 기록 ----------------
    def is_job_processed(self, job_id: str) -> bool:
        """이 직무를 분석한 적이 있는지"""

    def is_course_processed(self, course_id: str) -> bool:
        """이 과목의 관련 직무를 추출한 적이 있는지"""

    def save_course_links(self, course_id: str, links: list[CourseJobLink]) -> None:
        """과목 1개의 연결을 저장하고 '분석 끝남'으로 표시 (기존 연결은 교체)"""

    def mark_job_processed(self, job_id: str) -> None:
        """직무를 '분석 끝남'으로 표시"""


logger = logging.getLogger(__name__)

DEFAULT_SAMPLE_PATH = Path(__file__).parent / "sample_roadmap.json"
DEFAULT_STORE_PATH = Path(__file__).parent / "roadmap_store.json"


# ======================================================================
# 샘플 저장소 (JSON 파일, DB 연결 전 임시)
#   - 시작할 때: 저장 파일(roadmap_store.json)이 있으면 그걸 읽고,
#                없으면 샘플(sample_roadmap.json)에서 시작
#   - 쓸 때: 저장 파일에만 씀 (샘플 파일은 건드리지 않음)
#   - 서버의 여러 요청이 동시에 써도 꼬이지 않게 잠금(lock) 사용
# ======================================================================
class SampleRoadmapRepository:
    def __init__(self, sample_path: Path = DEFAULT_SAMPLE_PATH, store_path: Path | None = DEFAULT_STORE_PATH):
        self._store_path = Path(store_path) if store_path else None
        self._lock = threading.Lock()

        sample = json.loads(Path(sample_path).read_text(encoding="utf-8"))
        state, source = sample, Path(sample_path).name
        if self._store_path and self._store_path.exists():
            state = json.loads(self._store_path.read_text(encoding="utf-8"))
            source = self._store_path.name

        self._courses = [Course(**c) for c in sample["courses"]]
        self._jobs = [Job(**j) for j in sample["jobs"]]
        self._job_units = sample["job_units"]
        self._links = [CourseJobLink(**l) for l in state["links"]]
        self._processed_jobs = set(state.get("processed_jobs", []))
        self._processed_courses = set(state.get("processed_courses", []))
        logger.info(
            "[저장소] %s 읽음 (과목 %d, 직무 %d, 연결 %d, 분석된 직무 %d, 분석된 과목 %d)",
            source,
            len(self._courses), len(self._jobs), len(self._links),
            len(self._processed_jobs), len(self._processed_courses),
        )

    # ---------------- 읽기 ----------------
    def find_job(self, name: str) -> Job | None:
        return next((j for j in self._jobs if j.name == name), None)

    def list_jobs(self) -> list[Job]:
        return list(self._jobs)

    def list_courses(self, semester: str | None = None) -> list[Course]:
        return [c for c in self._courses if semester is None or c.semester == semester]

    def list_links(
        self, job_id: str | None = None, course_ids: list[str] | None = None
    ) -> list[CourseJobLink]:
        return [
            l for l in self._links
            if (job_id is None or l.job_id == job_id)
            and (course_ids is None or l.course_id in course_ids)
        ]

    def list_job_units(self, job_id: str) -> list[str]:
        return list(self._job_units.get(job_id, []))

    # ---------------- 분석 기록 ----------------
    def is_job_processed(self, job_id: str) -> bool:
        return job_id in self._processed_jobs

    def is_course_processed(self, course_id: str) -> bool:
        return course_id in self._processed_courses

    def save_course_links(self, course_id: str, links: list[CourseJobLink]) -> None:
        with self._lock:
            self._links = [l for l in self._links if l.course_id != course_id] + list(links)
            self._processed_courses.add(course_id)
            self._persist()
        logger.info("    [저장소] 과목 %s 연결 %d개 저장", course_id, len(links))

    def mark_job_processed(self, job_id: str) -> None:
        with self._lock:
            self._processed_jobs.add(job_id)
            self._persist()
        logger.info("    [저장소] 직무 %s 분석 끝남 표시", job_id)

    # ------------------------------------------------------------------
    # 현재 상태를 저장 파일에 기록 (store_path가 None이면 메모리에만 유지)
    # ------------------------------------------------------------------
    def _persist(self) -> None:
        if not self._store_path:
            return
        data = {
            "processed_jobs": sorted(self._processed_jobs),
            "processed_courses": sorted(self._processed_courses),
            "links": [asdict(l) for l in self._links],
        }
        self._store_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
