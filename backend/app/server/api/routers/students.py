"""학생 API 엔드포인트

POST /students/courses : 본문 {"studentId": "2471256"} 로 학번을 받으면 그 학생의 과목을 학기별로 돌려줌
  - 학번이 주소(URL)에 드러나지 않게 본문으로 받음 (학번은 로그에도 남기지 않음)
  - 학번은 문자열 그대로 비교 (7자리 형식 검사 없음), 숫자나 빈 문자열이면 422
  - 없는 학번은 404

POST /students/login : 본문 {"studentId": "2471256", "password": "test1234"}
  - 데모용: 모든 가상 학생의 비밀번호는 DEMO_STUDENT_PASSWORD(test1234) 하나
  - 학번이 없거나 비밀번호가 틀리면 둘 다 401 (어느 쪽이 틀렸는지 알려 주지 않음)
  - 응답은 프론트 사용자 객체 모양(camelCase): 학번·이름·학과·학년·학기·트랙. 수강 과목은 /students/courses 로 따로 받음
"""
import hmac

from fastapi import APIRouter, Depends, HTTPException

from app.helpers.config import DEMO_STUDENT_PASSWORD

from app.repositories.student_repository import StudentRepository
from ..deps import get_student_repository
from ..schemas.students import (
    CourseOut, LoginRequest, LoginResponse, SemesterOut,
    StudentCoursesRequest, StudentCoursesResponse, TracksOut,
)

router = APIRouter(prefix="/students", tags=["students"])


# ======================================================================
# 학번 → 학기별 수강 과목 (JSON 순서 유지)
#   POST /students/courses   본문: {"studentId": "2471256"}
# ======================================================================
@router.post("/courses", response_model=StudentCoursesResponse)
def get_student_courses(body: StudentCoursesRequest, repo: StudentRepository = Depends(get_student_repository)):
    student = repo.get_student(body.studentId)
    if student is None:
        raise HTTPException(status_code=404, detail=f"학생을 찾을 수 없습니다: {body.studentId}")

    semesters: dict[str, list[CourseOut]] = {}      # dict는 넣은 순서를 유지함
    for c in student.courses:
        semesters.setdefault(c.semester, []).append(
            CourseOut(code=c.code, name=c.name, credits=c.credits, category=c.category, inProgress=c.in_progress)
        )
    return StudentCoursesResponse(
        studentId=student.id,
        name=student.name,
        semesters=[SemesterOut(semester=s, courses=cs) for s, cs in semesters.items()],
    )


# ======================================================================
# 로그인 (데모용, 세션·토큰 없음)
#   POST /students/login   본문: {"studentId": "2471256", "password": "test1234"}
# ======================================================================
@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, repo: StudentRepository = Depends(get_student_repository)):
    student = repo.get_student(body.studentId)
    password_ok = hmac.compare_digest(body.password.encode(), DEMO_STUDENT_PASSWORD.encode())
    if student is None or not password_ok:
        raise HTTPException(status_code=401, detail="아이디 또는 비밀번호가 맞지 않습니다")

    tracks = student.tracks
    return LoginResponse(
        studentId=student.id,
        name=student.name,
        department=student.department,
        grade=student.grade,
        semester=student.semester,
        finishedAll=student.finished_all,
        tracks=TracksOut(first=tracks[0], second=tracks[1] if len(tracks) > 1 else None) if tracks else None,
    )
