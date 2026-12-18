"""학생 API 엔드포인트

POST /students/courses : 본문 {"studentId": "2471256"} 로 학번을 받으면 그 학생의 과목을 학기별로 돌려줌
  - 학번이 주소(URL)에 드러나지 않게 본문으로 받음 (학번은 로그에도 남기지 않음)
  - 학번은 문자열 그대로 비교 (7자리 형식 검사 없음), 숫자나 빈 문자열이면 422
  - 없는 학번은 404
"""
from fastapi import APIRouter, Depends, HTTPException

from app.repositories.student_repository import StudentRepository
from ..deps import get_student_repository
from ..schemas.students import CourseOut, SemesterOut, StudentCoursesRequest, StudentCoursesResponse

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
