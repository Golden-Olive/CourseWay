"""데이터 접근 계층 (Repository 패턴)

서비스와 배치는 RoadmapRepository 인터페이스만 알고, 실제 저장소는 모름
- 실제 저장소: DBRoadmapRepository (app/repositories/db_roadmap_repository.py, MySQL)
  create_roadmap_repository에서 만들어서 반환 (서비스, 라우터, 배치는 저장소 종류를 모름)

저장하는 것 (DB 표)
- 직업 → 직무 : job_duties
- 직무 → 과목 : duty_courses
- 직업 기본 로드맵 : roadmaps + roadmap_courses (과목 + 학기)
"""
from typing import Protocol

from app.domain.models import Course, Duty, DutyCourseLink, Job, JobField, RoadmapCourse


# ======================================================================
# 저장소 인터페이스
#   - 읽기: 화면(API)과 배치가 사용
#   - 분석 기록: 배치·실시간 분석이 사용
# ======================================================================
class RoadmapRepository(Protocol):
    # ---------------- 읽기 ----------------
    def find_job(self, name: str) -> Job | None:
        """직업 이름으로 직업 1개 찾기 (없으면 None)"""

    def list_jobs(self) -> list[Job]:
        """전체 직업 목록"""

    def list_fields(self) -> list[JobField]:
        """분야 목록 + 분야별 직업 (직업 선택 화면용, job_fields / jobs)"""

    def list_courses(self, semester: str | None = None) -> list[Course]:
        """과목 목록 (semester를 주면 그 학기만)"""

    def list_job_duties(self, job_id: str) -> list[Duty]:
        """직업의 직무 목록 (job_duties)"""

    def get_duties(self, duty_ids: list[str]) -> list[Duty]:
        """직무 id로 직무 찾기 (이름 표시용)"""

    def list_links(
        self, duty_ids: list[str] | None = None, course_ids: list[str] | None = None
    ) -> list[DutyCourseLink]:
        """직무-과목 연결 목록 (직무 기준 또는 과목 기준으로 필터)"""

    # ---------------- 분석 기록 ----------------
    def is_job_processed(self, job_id: str) -> bool:
        """이 직업을 분석한 적이 있는지"""

    def is_duty_processed(self, duty_id: str) -> bool:
        """이 직무의 관련 과목을 뽑은 적이 있는지"""

    def save_job_duties(self, job_id: str, duties: list[Duty]) -> None:
        """직업 → 직무 저장 (기존 것은 교체)"""

    def save_duty_links(self, duty_id: str, links: list[DutyCourseLink]) -> None:
        """직무 1개의 과목 연결 저장 (기존 연결은 교체)"""

    def list_roadmap_courses(self, job_id: str) -> list[RoadmapCourse]:
        """직업의 관련 과목 + 기여도 (배치가 저장한 직무 → 과목, 학기·학점은 비워 둠)"""

    def save_job_roadmap(self, job_id: str, placements: dict[str, int], job_rank: int = 1) -> None:
        """직업 로드맵 저장 ({과목 id: semester_no 1~8}, 기존 것은 교체, job_rank = 트랙 세트 순위, 1 = 기본)"""

    def get_job_roadmap(self, job_id: str, job_rank: int = 1) -> dict[str, int]:
        """저장된 직업 로드맵 ({과목 id: semester_no 1~8}, 없으면 빈 dict, job_rank 1 = 기본)"""

    def has_job_roadmap(self, job_id: str, job_rank: int = 1) -> bool:
        """이 순위 트랙 세트의 로드맵을 저장한 적 있는지"""

    def save_job_tracks(self, job_id: str, track_names: list[str]) -> None:
        """직업 추천 트랙 저장 (DB는 트랙 세트 저장소가 job_track_matches에 쓰므로 아무것도 안 함)"""

    def list_job_tracks(self, job_id: str) -> list[str]:
        """직업 추천 트랙 이름 목록 (1위 트랙 세트, 없으면 빈 목록)"""

    def mark_job_processed(self, job_id: str) -> None:
        """직업을 '분석 끝남'으로 표시"""


# ======================================================================
# 실제 저장소 만들기 (서버와 배치가 둘 다 여기서 받음)
#   - backend/.env의 DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME으로 MySQL 접속
#   - DB만 읽음 (그래프 파일은 안 읽음, 필수 과목은 DB course_tracks에서)
# ======================================================================
DB_KEYS = ["DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME"]


def create_db_engine():
    """backend/.env의 DB 정보로 MySQL 접속 엔진 만들기 (저장소, 기본 데이터 적재가 같이 씀)"""
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL

    from app.helpers.env import load_env_value

    env = {key: load_env_value(key) for key in DB_KEYS}
    missing = [k for k in ("DB_HOST", "DB_USER", "DB_NAME") if not env[k]]
    if missing:
        raise RuntimeError(f"backend/.env에 DB 접속 정보가 없습니다: {', '.join(missing)}")

    url = URL.create(
        "mysql+pymysql",
        username=env["DB_USER"],
        password=env["DB_PASSWORD"] or None,
        host=env["DB_HOST"],
        port=int(env["DB_PORT"] or 3306),
        database=env["DB_NAME"],
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, pool_pre_ping=True)


def create_roadmap_repository() -> RoadmapRepository:
    from app.repositories.db_roadmap_repository import DBRoadmapRepository

    return DBRoadmapRepository(create_db_engine())
