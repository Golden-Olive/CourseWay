"""API 요청·응답 형태 (Pydantic) — POST /students/job-analysis (학생의 직무분석)

필드 이름은 프론트에서 바로 쓰도록 camelCase 그대로 둠
"""
from pydantic import BaseModel, Field, StrictStr


class JobAnalysisRequest(BaseModel):
    studentId: StrictStr = Field(min_length=1)   # 학번 (문자열만 허용, 숫자·빈 문자열은 422)


class ProfileOut(BaseModel):
    name: str
    status: str            # 이수 현황 (예: "2학년 2학기까지 이수")
    majors: list[str]      # 전공 트랙
    summary: str


class CompetencyOut(BaseModel):
    id: str
    ncsCode: str           # NCS 세분류 코드
    name: str
    level: int             # 나의 수준 0~100
    grid: tuple[int, int]  # 3D 도시의 건물 위치 [행, 열]
    evidenceCourses: list[str]     # 근거 과목의 학수번호


class CommonCompetencyOut(BaseModel):
    id: str
    name: str
    level: int             # 0~100
    evidence: str          # 근거 (없으면 빈 문자열)


class RequirementOut(BaseModel):
    id: str                # 직무 역량 또는 공통 역량의 id
    required: int          # 기업이 요구하는 수준 0~100


class RecommendedCourseOut(BaseModel):
    code: str              # 학수번호
    name: str
    semester: str          # "1-1" ~ "4-2"


class CompanyOut(BaseModel):
    id: str
    name: str
    role: str              # 추천 직무
    industry: str
    website: str
    description: str
    pick: bool             # 부기픽이면 true
    certificates: list[str]        # 권장 자격증
    advice: str
    requirements: list[RequirementOut]
    recommendedCourses: list[RecommendedCourseOut]   # 없으면 빈 배열
    nextSteps: list[str]                             # 없으면 빈 배열


class JobAnalysisResponse(BaseModel):
    studentId: str         # 학번 (문자열)
    profile: ProfileOut
    competencies: list[CompetencyOut]
    commonCompetencies: list[CommonCompetencyOut]
    ownedCertificates: list[str]
    companies: list[CompanyOut]
