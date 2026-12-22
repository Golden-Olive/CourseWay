"""적재 단위 레코드(DTO). courses.json 과목 하나를 과목·소속 트랙·분반 계획서로 나눠 담는다."""
from dataclasses import dataclass


@dataclass(frozen=True)
class MembershipRecord:
    """course_tracks 한 행. track_code는 DB에 넣기 전에 tracks.code로 track_id를 찾는다."""
    course_code: str
    track_code: str
    category: str      # 전공필수 / 전공선택 / 교양필수 / 교양선택 / 일반선택


@dataclass(frozen=True)
class SectionRecord:
    """course_sections 한 행 (plans의 값 하나). outcomes·weeks는 DB에 JSON으로 넣는다."""
    plan_key: str
    course_code: str
    semester: str
    section: str
    name: str
    credit_type: str | None
    target_year: int | None
    time_room: str | None
    professor: str | None
    department: str | None
    overview: str | None
    goal: str | None
    prerequisite: str | None
    textbook: str | None
    reference: str | None
    grade_attendance: int
    grade_midterm: int
    grade_final: int
    grade_assignment: int
    grade_presentation: int
    grade_attitude: int
    uses_ai: bool
    pbl: bool
    english_class: bool
    capstone: bool
    outcomes: tuple[str, ...]
    weeks: tuple[dict, ...]


@dataclass(frozen=True)
class CourseRecord:
    """courses 한 행. department_id는 DB에 넣을 때 소속 트랙의 학부로 정한다."""
    code: str
    name: str
    credits: int | None
    description: str | None


@dataclass(frozen=True)
class CourseCatalog:
    """courses.json 전체. 각 목록은 파일에 나온 순서를 따른다."""
    courses: tuple[CourseRecord, ...]
    memberships: tuple[MembershipRecord, ...]
    sections: tuple[SectionRecord, ...]

    def __len__(self):
        """BaseImporter가 len(records)로 적재 개수를 적으므로 과목 개수를 돌려준다."""
        return len(self.courses)
