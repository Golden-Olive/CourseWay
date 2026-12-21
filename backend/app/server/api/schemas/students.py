"""API 요청·응답 형태 (Pydantic) — POST /students/courses (학생의 학기별 과목)

필드 이름은 프론트에서 바로 쓰도록 camelCase 그대로 둠
"""
from pydantic import BaseModel, Field, StrictStr


class StudentCoursesRequest(BaseModel):
    studentId: StrictStr = Field(min_length=1)   # 학번 (문자열만 허용, 숫자·빈 문자열은 422)


class CourseOut(BaseModel):
    code: str              # 학수번호
    name: str
    credits: int
    category: str          # 전공필수, 교양필수 등
    inProgress: bool       # 수강 중이면 true (성적 없음)


class SemesterOut(BaseModel):
    semester: str          # "1-1" ~ "4-2"
    courses: list[CourseOut]


class StudentCoursesResponse(BaseModel):
    studentId: str         # 학번 (문자열)
    name: str
    semesters: list[SemesterOut]   # 학기 순
