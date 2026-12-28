"""내 로드맵 API 엔드포인트 (user_roadmaps: 유저 ↔ 로드맵 해시)

GET /students/me/roadmaps                 : 로그인한 학생이 연 로드맵 목록 (최근에 연 순서)
GET /students/me/roadmaps/{hash}/courses  : 그 로드맵에서 고른 과목 (이름·학점 포함)
PUT /students/me/roadmaps/{hash}/courses  : 그 로드맵에서 고른 과목 저장
- 학번은 토큰에서만 읽음 → 다른 학생의 기록은 볼 수도 고칠 수도 없음 (남의 것·없는 해시는 똑같이 404)
- 기록은 로그인하고 GET /sangsang/roadmap을 받을 때 자동으로 생김 (routers/sangsang.py)
"""
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Path

from app.repositories.user_roadmap_repository import UserRoadmapRepository
from ..deps import get_current_student_id, get_user_roadmap_repository
from ..schemas.user_roadmaps import SaveCoursesRequest, SelectedCourseOut, SelectedCoursesResponse, UserRoadmapOut

router = APIRouter(prefix="/students/me/roadmaps", tags=["students"])

HASH = Path(pattern="^[0-9a-f]{64}$")
NOT_MINE = "내 로드맵에 없는 로드맵입니다"


@router.get("", response_model=list[UserRoadmapOut])
def list_my_roadmaps(current_id: str = Depends(get_current_student_id),
                     repo: UserRoadmapRepository = Depends(get_user_roadmap_repository)):
    return [UserRoadmapOut(hash=r.hash, job=r.job_name, set=r.track_set, selectedCourses=r.selected_courses,
                           createdAt=r.created_at.replace(tzinfo=timezone.utc),
                           lastOpenedAt=r.last_opened_at.replace(tzinfo=timezone.utc))
            for r in repo.list_for(current_id)]


@router.get("/{hash}/courses", response_model=SelectedCoursesResponse)
def get_my_courses(hash: str = HASH, current_id: str = Depends(get_current_student_id),
                   repo: UserRoadmapRepository = Depends(get_user_roadmap_repository)):
    mine = repo.get(current_id, hash)
    if mine is None:
        raise HTTPException(status_code=404, detail=NOT_MINE)
    courses = None
    if mine.selected_courses is not None:
        info = repo.course_info(mine.selected_courses)
        courses = []
        for code in mine.selected_courses:
            name, credits = info.get(code, (None, None))
            courses.append(SelectedCourseOut(code=code, name=name, credits=credits))
    return SelectedCoursesResponse(hash=mine.hash, job=mine.job_name, set=mine.track_set, courses=courses)


@router.put("/{hash}/courses", status_code=204)
def save_my_courses(body: SaveCoursesRequest, hash: str = HASH,
                    current_id: str = Depends(get_current_student_id),
                    repo: UserRoadmapRepository = Depends(get_user_roadmap_repository)):
    courses = None if body.courses is None else list(dict.fromkeys(body.courses))   # 중복 제거 (순서 유지)
    if not repo.save_courses(current_id, hash, courses):
        raise HTTPException(status_code=404, detail=NOT_MINE)
