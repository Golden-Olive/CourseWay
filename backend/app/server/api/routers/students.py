"""학생 API 엔드포인트 (데이터는 DB users, user_* 표)

POST /students/login : 본문 {"studentId": "2471256", "password": "..."}
  - DB의 비밀번호 해시(scrypt)로 확인, 성공하면 JWT 접근 토큰(accessToken)과 학생 정보를 돌려줌
  - 학번이 없거나 비밀번호가 틀리면 둘 다 401 (어느 쪽이 틀렸는지 알려 주지 않음, 없는 학번도 같은 시간 동안 해시 계산)
  - 응답의 사용자 부분은 프론트 사용자 객체 모양(camelCase): 학번·이름·학과·학년·학기·트랙

GET /students/me : 헤더 Authorization: Bearer <accessToken> → 로그인한 학생 정보 (로그인 응답에서 토큰만 뺀 모양)

POST /students/token/refresh : 헤더 Authorization: Bearer <accessToken> → 새 토큰 (유효 시간이 처음부터 다시 시작)
  - 만료되기 전의 토큰으로만 받을 수 있음 (만료·위조·지워진 계정은 401). 이전 토큰도 자기 만료 시각까지는 유효함

POST /students/courses : 헤더 Authorization: Bearer <accessToken>, 본문 {"studentId": "2471256"}
  - 학번이 주소(URL)에 드러나지 않게 본문으로 받음 (학번은 로그에도 남기지 않음)
  - 토큰 없음·만료 401, 본문 학번이 토큰의 학번과 다르면 403 (본인 것만 조회)
  - 학번은 문자열 그대로 비교 (7자리 형식 검사 없음), 숫자나 빈 문자열이면 422
"""
from fastapi import APIRouter, Depends, HTTPException

from app.auth.passwords import DUMMY_HASH, verify_password
from app.auth.tokens import AuthConfigError, check_config, create_access_token
from app.domain.models import Student
from app.repositories.student_repository import StudentRepository
from app.repositories.user_account_repository import UserAccountRepository
from ..deps import ensure_own, get_account_repository, get_current_student_id, get_student_repository
from ..schemas.students import (
    CourseOut, LoginRequest, LoginResponse, SemesterOut,
    StudentCoursesRequest, StudentCoursesResponse, StudentProfileOut, TokenOut, TracksOut,
)

router = APIRouter(prefix="/students", tags=["students"])

LOGIN_FAILED = "아이디 또는 비밀번호가 맞지 않습니다"


# ======================================================================
# 학번 → 학기별 수강 과목 (학기 순, 학기 안은 JSON 순서 유지)
#   POST /students/courses   본문: {"studentId": "2471256"}
# ======================================================================
@router.post("/courses", response_model=StudentCoursesResponse)
def get_student_courses(body: StudentCoursesRequest, current_id: str = Depends(get_current_student_id),
                        repo: StudentRepository = Depends(get_student_repository)):
    ensure_own(body.studentId, current_id)
    student = repo.get_student(body.studentId)
    if student is None:
        raise HTTPException(status_code=404, detail=f"학생을 찾을 수 없습니다: {body.studentId}")

    semesters: dict[str, list[CourseOut]] = {}      # dict는 넣은 순서를 유지함
    for c in student.courses:
        semesters.setdefault(c.semester, []).append(
            CourseOut(code=c.code, name=c.name, credits=c.credits, category=c.category, inProgress=c.in_progress,
                      description=c.description)
        )
    return StudentCoursesResponse(
        studentId=student.id,
        name=student.name,
        semesters=[SemesterOut(semester=s, courses=cs) for s, cs in semesters.items()],
    )


# ======================================================================
# 로그인
#   POST /students/login   본문: {"studentId": "2471256", "password": "..."}
# ======================================================================
@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, repo: StudentRepository = Depends(get_student_repository),
          accounts: UserAccountRepository = Depends(get_account_repository)):
    try:
        minutes = check_config()                       # JWT_SECRET이 없으면 비밀번호를 보기 전에 503
    except AuthConfigError as e:
        raise HTTPException(status_code=503, detail=str(e))

    stored = accounts.get_password_hash(body.studentId)
    password_ok = verify_password(body.password, stored or DUMMY_HASH) and stored is not None
    student = repo.get_student(body.studentId) if password_ok else None
    if student is None:
        raise HTTPException(status_code=401, detail=LOGIN_FAILED)

    accounts.record_login(student.id)
    return LoginResponse(
        **_profile(student).model_dump(),
        accessToken=create_access_token(student.id),
        expiresIn=minutes * 60,
    )


# ======================================================================
# 로그인한 학생 정보
#   GET /students/me   헤더: Authorization: Bearer <accessToken>
# ======================================================================
@router.get("/me", response_model=StudentProfileOut)
def me(current_id: str = Depends(get_current_student_id), repo: StudentRepository = Depends(get_student_repository)):
    return _profile(_logged_in(current_id, repo))


# ======================================================================
# 토큰 재발급 (프론트가 쓰는 동안 30분마다 부름)
#   POST /students/token/refresh   헤더: Authorization: Bearer <accessToken>
# ======================================================================
@router.post("/token/refresh", response_model=TokenOut)
def refresh_token(current_id: str = Depends(get_current_student_id),
                  repo: StudentRepository = Depends(get_student_repository)):
    student = _logged_in(current_id, repo)
    try:
        return TokenOut(accessToken=create_access_token(student.id), expiresIn=check_config() * 60)
    except AuthConfigError as e:
        raise HTTPException(status_code=503, detail=str(e))


def _logged_in(current_id: str, repo: StudentRepository) -> Student:
    student = repo.get_student(current_id)
    if student is None:                                # 토큰은 맞지만 계정이 지워짐
        raise HTTPException(status_code=401, detail="로그인이 만료되었거나 올바르지 않습니다",
                            headers={"WWW-Authenticate": "Bearer"})
    return student


def _profile(student: Student) -> StudentProfileOut:
    tracks = student.tracks
    return StudentProfileOut(
        studentId=student.id,
        name=student.name,
        department=student.department,
        grade=student.grade,
        semester=student.semester,
        finishedAll=student.finished_all,
        tracks=TracksOut(first=tracks[0], second=tracks[1] if len(tracks) > 1 else None) if tracks else None,
    )
