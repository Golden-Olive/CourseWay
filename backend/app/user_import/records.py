"""적재 단위 레코드(DTO). 학생 1명 = StudentRecord 1개 (직무분석은 job_analysis에 붙음)."""
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class MajorRecord:
    priority: int          # 1=제1트랙(또는 학과), 2=제2트랙
    kind: str              # 트랙 / 학과
    code: str              # tracks.code
    name: str


@dataclass(frozen=True)
class TakenCourseRecord:
    semester_no: int       # 1~8
    sort_order: int
    code: str
    name: str
    credits: int
    category: str | None
    grade: str | None
    grade_point: float | None
    in_progress: bool


@dataclass(frozen=True)
class CertificateRecord:
    name: str
    issuer: str | None
    acquired: str | None


@dataclass(frozen=True)
class ProgramRecord:
    name: str
    points: int
    period_start: date | None
    period_end: date | None
    completed: bool
    program_id: int | None = None   # programs.id (JSON의 programId). 옛 형식(이름만)이면 None


@dataclass(frozen=True)
class CompetencyRecord:
    ncs_code: str
    name: str
    level: int
    grid_row: int
    grid_col: int
    evidence_courses: tuple[str, ...]


@dataclass(frozen=True)
class CommonCompetencyRecord:
    key: str
    name: str
    level: int
    evidence: str | None


@dataclass(frozen=True)
class CompanyRecord:
    """companies 한 행 (공개 정보, 학생과 무관)"""
    code: str
    name: str
    industry: str | None
    website: str | None
    description: str | None


@dataclass(frozen=True)
class RecommendedCourseRecord:
    code: str
    name: str
    semester_no: int


@dataclass(frozen=True)
class CompanyMatchRecord:
    company: CompanyRecord
    role: str
    pick: bool
    advice: str | None
    certificates: tuple[str, ...]
    next_steps: tuple[str, ...]
    requirements: tuple[tuple[str, int], ...]           # (역량 키, 요구 수준)
    recommended_courses: tuple[RecommendedCourseRecord, ...]


@dataclass(frozen=True)
class JobAnalysisRecord:
    status_label: str
    summary: str | None
    competencies: tuple[CompetencyRecord, ...]
    common_competencies: tuple[CommonCompetencyRecord, ...]
    matches: tuple[CompanyMatchRecord, ...]


@dataclass(frozen=True)
class StudentRecord:
    student_id: str
    name: str
    college: str | None
    enrollment_status: str | None
    admission_year: int | None
    cumulative_gpa: float | None
    completed_semesters: int          # 0~8
    majors: tuple[MajorRecord, ...]
    courses: tuple[TakenCourseRecord, ...]
    certificates: tuple[CertificateRecord, ...] = ()
    programs: tuple[ProgramRecord, ...] = ()
    job_analysis: JobAnalysisRecord | None = field(default=None)

    @property
    def current_semester_no(self) -> int:
        """수강 중이면 그 학기, 이수를 마쳤으면 다음 학기, 4-2까지 마쳤으면 8"""
        return min(self.completed_semesters + 1, 8)
