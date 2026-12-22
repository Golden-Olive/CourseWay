"""검색용 읽기 저장소 (Repository 패턴)

검색 서비스는 SearchRepository 인터페이스만 알고, 실제 DB는 모름
- 실제 저장소: DBSearchRepository (app/repositories/db_chat_repository.py, MySQL)
- 읽기만 함 (쓰기 없음)

코드 ↔ DB 연결 (그래프 키 = DB code 칼럼)
- 직업 code = jobs.code, 과목 code = courses.code
"""
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class JobRow:
    code: str
    name: str
    field: str | None = None          # 분야 이름 (job_fields.name)
    description: str | None = None


@dataclass(frozen=True)
class CourseRow:
    code: str
    name: str
    credits: int | None
    semester_no: int | None            # 1~8 (1=1-1, 8=4-2), 모르면 None
    category: str | None = None        # 이수구분 (전공필수, 전공선택, 교양필수, 교양선택, 일반선택)
    job_related: bool = False          # 직업 관련 과목 (직무 → 과목 연결에 있음)


@dataclass(frozen=True)
class SemesterPick:
    """학기 일반 추천 후보 (직업·트랙 기준 없이): 교육과정에서 그 학기에 권장된 전공 과목"""
    name: str
    credits: int | None
    semester_no: int                   # 권장 학기 (1~8)
    department: str                    # 그 학기에 권장하는 학부 (curriculum_courses.department_id)
    tracks: int                        # 이 과목이 들어 있는 전공 트랙·학과 수 (많을수록 여러 진로에 공통)
    required: int                      # 그중 전공필수인 트랙 수
    unlocks: int                       # 이 과목을 선수과목으로 두는 과목 수 (먼저 들어야 뒤가 열림)


@dataclass(frozen=True)
class CourseDetail:
    code: str
    name: str
    credits: int | None
    description: str | None
    semesters: list[int] = field(default_factory=list)              # 교육과정 권장 학기 (1~8)
    tracks: list[tuple[str, str]] = field(default_factory=list)     # [(트랙 이름, 이수구분)]
    prerequisites: list[str] = field(default_factory=list)          # 선수 과목 이름


@dataclass(frozen=True)
class DutyDetail:
    code: str
    name: str
    path: list[str] = field(default_factory=list)          # 대분류 > 중분류 > 소분류
    units: list[str] = field(default_factory=list)         # 능력단위 이름 (DB에 없음 → 검색이 NCS 파일·지식그래프로 채움)
    courses: list[tuple[str, float]] = field(default_factory=list)   # (과목 이름, 기여도 0~1), 기여도 높은 순
    jobs: list[str] = field(default_factory=list)          # 이 직무를 가진 직업


class SearchRepository(Protocol):
    def list_jobs(self) -> list[JobRow]:
        """전체 직업 (분야, 설명 포함)"""

    def job_duty_map(self) -> dict[str, list[str]]:
        """직업 code → 직무(NCS 세분류) 이름 목록"""

    def list_track_names(self) -> list[str]:
        """전체 트랙 이름"""

    def list_course_names(self) -> list[str]:
        """전체 과목 이름"""

    def job_tracks(self, job_code: str) -> list[str]:
        """직업 추천 트랙 이름 (job_track_matches의 1위 트랙 세트)"""

    def job_top_set_reason(self, job_code: str) -> str:
        """1위 트랙 세트의 추천 이유 (job_track_matches.track_reason, 없으면 빈 문자열)"""

    def job_roadmap(self, job_code: str) -> list[CourseRow]:
        """직업 기본 로드맵 과목 (학기, 추천 트랙 기준 이수구분, 직업 관련 여부)"""

    def track_courses(self, track_name: str) -> list[CourseRow]:
        """트랙 과목 (이수구분, 교육과정 학기)"""

    def semester_picks(self, semester_nos: list[int]) -> list[SemesterPick]:
        """학기 → 교육과정 권장 전공 과목 (학부별, 트랙 수·전공필수 수·뒤 과목 수 포함)"""

    def jobs_with_roadmap(self, limit: int) -> list[str]:
        """기본 로드맵이 이미 저장된 직업 이름 (예시 질문용: 바로 답할 수 있는 직업)"""

    def course_variants(self, course_name: str) -> list[CourseDetail]:
        """과목 이름으로 과목 정보 (학기, 트랙, 선수 과목) — 이름이 같아도 학수번호가 다르면 따로 (학수번호 순)"""

    def list_duty_names(self) -> list[str]:
        """전체 직무(NCS 세분류) 이름"""

    def duty_detail(self, duty_name: str) -> DutyDetail | None:
        """직무 이름으로 직무 정보 (분류, 능력단위, 관련 과목, 이 직무를 가진 직업)"""
