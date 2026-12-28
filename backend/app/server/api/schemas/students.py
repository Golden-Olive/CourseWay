"""API 요청·응답 형태 (Pydantic) — POST /students/courses (학생의 학기별 과목), POST /students/login (로그인),
GET /students/me (로그인한 학생), POST /students/token/refresh (토큰 재발급)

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
    description: str = ""  # 과목 설명 (없으면 빈 문자열)


class SemesterOut(BaseModel):
    semester: str          # "1-1" ~ "4-2"
    courses: list[CourseOut]


class StudentCoursesResponse(BaseModel):
    studentId: str         # 학번 (문자열)
    name: str
    semesters: list[SemesterOut]   # 학기 순


# ----------------------------------------------------------------------
# POST /students/login
#   응답은 프론트 사용자 객체(mocks/users.json과 같은 모양)로 바로 씀
# ----------------------------------------------------------------------
class LoginRequest(BaseModel):
    studentId: StrictStr = Field(min_length=1)
    password: StrictStr = Field(min_length=1)


class TracksOut(BaseModel):
    first: str | None = None    # 제1트랙
    second: str | None = None   # 제2트랙


class StudentProfileOut(BaseModel):
    """GET /students/me 응답, 로그인 응답의 사용자 부분"""
    studentId: str
    name: str
    department: str | None     # 학과 이름 (학과 없이 입학했으면 단과대 이름)
    grade: int                 # 지금 학년 (다음에 들을 학기 기준)
    semester: int              # 지금 학기
    finishedAll: bool          # 4학년 2학기까지 모두 이수
    tracks: TracksOut | None   # 트랙이 없으면(학과 소속) null
    # 수강 과목은 넣지 않음 → POST /students/courses 로 따로 받음


class TokenOut(BaseModel):
    """POST /students/token/refresh 응답, 로그인 응답의 토큰 부분"""
    accessToken: str           # 이후 요청에 Authorization: Bearer <accessToken> 으로 보냄
    tokenType: str = "bearer"
    expiresIn: int             # 토큰 유효 시간(초). 프론트는 무동작 로그아웃 시간으로도 씀


class LoginResponse(StudentProfileOut, TokenOut):
    pass
