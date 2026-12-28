"""상상로드 API 응답 형태 (Pydantic) — 직업으로 시작 / 트랙으로 시작 → 로드맵"""
from pydantic import BaseModel


# ======================================================================
# 공통
# ======================================================================
class TrackRef(BaseModel):
    code: str                 # 트랙 코드 (그래프 트랙 코드, 세트를 고를 때 이 값을 보냄)
    name: str                 # 트랙 이름


class EvidenceOut(BaseModel):
    """추천 근거 하나: 어느 트랙의 어떤 과목이 어떤 직무와 이어지는지"""
    track: str                # 트랙 이름
    course_code: str
    course_name: str
    isu_type: str             # 그 트랙에서의 이수구분 (전필, 전기, 전선 …)
    weight: float             # 점수에 더한 값
    duties: list[str] = []    # 이어지는 직무 이름


# ======================================================================
# GET /sangsang/tracks  (트랙으로 시작: 고를 수 있는 것)
# ======================================================================
class TrackOptionOut(BaseModel):
    """/tracks 전용 (다른 응답의 TrackRef는 그대로): 트랙·학과 + 소속"""
    code: str                 # 트랙 코드 (세트를 고를 때 이 값을 보냄)
    name: str                 # 트랙·학과 이름
    group: str                # 소속 학부·단과대 (DB departments.name = input/hansung_depts_tracks.csv group), 모르면 "미분류"


class TracksResponse(BaseModel):
    tracks: list[TrackOptionOut]        # 트랙 (2개를 고름)
    departments: list[TrackOptionOut]   # 학과 (1개만 고름, 트랙과 같이 못 고름)


# ======================================================================
# GET /sangsang/job/sets?job=  (직업으로 시작: 직무 + 트랙 세트 추천)
# ======================================================================
class DutyOut(BaseModel):
    code: str
    name: str
    relevance: float | None = None    # 직업과의 연관 점수 0~100


class TrackSetOut(BaseModel):
    set: str                          # 세트 값 (로드맵 요청 때 그대로 보냄, 예: "V021,V022")
    rank: int                         # 1부터, 점수 높은 순서
    kind: str                         # 트랙 (트랙 2개) / 학과 (학과 1개)
    tracks: list[TrackRef]
    score: float                      # 1위 세트 대비 비율 (1위 = 1.0)
    reason: str                       # 추천 이유 (65~80자)
    evidence: list[EvidenceOut] = []
    missing_courses: list[str] = []   # 직업 관련 과목 중 이 세트에 없는 과목 이름
    roadmap_saved: bool = False       # 이 세트 로드맵이 이미 저장돼 있음 (누르면 바로 옴)


class JobSetsResponse(BaseModel):
    job: str
    code: str                         # 직업 코드
    duties: list[DutyOut]             # 이 직업에 필요한 직무 (찾은 순서)
    sets: list[TrackSetOut]           # 트랙 세트 전부 (순위순)


# ======================================================================
# GET /sangsang/track/jobs?set=  (트랙으로 시작: 직업 추천)
# ======================================================================
class JobMatchOut(BaseModel):
    rank: int
    job: str                          # 직업 이름 (로드맵 요청 때 그대로 보냄)
    code: str                         # 직업 코드
    score: float                      # 1위 직업 대비 비율 (1위 = 1.0)
    reason: str                       # 추천 이유 (65~80자)
    evidence: list[EvidenceOut] = []


class TrackJobsResponse(BaseModel):
    set: str                          # 고른 세트 (정렬한 코드, 예: "V021,V022")
    tracks: list[TrackRef]
    jobs: list[JobMatchOut]           # 추천 직업 전부 (순위순)


# ======================================================================
# GET /sangsang/roadmap?job=&set=  (두 흐름 공통: 로드맵)
# ======================================================================
class CourseDutyOut(BaseModel):
    code: str                         # NCS 직무(세분류) 코드
    name: str                         # 직무 이름
    selected: bool                    # 이 직업의 직무인지 (true가 먼저)
    relevance: float                  # 과목이 이 직무에 기여하는 정도 (0~1)
    ncs_units: list[str] = []         # 이 과목이 채우는 그 직무의 능력단위


class RoadmapCourseOut(BaseModel):
    code: str
    name: str
    credit: int | None = None
    reason: str                       # 들어간 이유 (직업 관련, 교양필수, ○○트랙 전필, 선수: ○○, 웹 보충 …)
    description: str = ""             # 과목 설명 (courses.json 개요, 예전 GET /roadmap과 같은 출처)
    duties: list[CourseDutyOut] = []  # 이 과목과 연결된 직무 (이 직업의 직무 먼저, 그다음 관련도 높은 순)


class RoadmapSemesterOut(BaseModel):
    semester: str                     # 1-1 ~ 4-2
    credits: int
    courses: list[RoadmapCourseOut]


class SetRoadmapResponse(BaseModel):
    job: str
    set: str
    tracks: list[TrackRef]
    total_credits: int
    semesters: list[RoadmapSemesterOut]   # 8학기 전부 (빈 학기는 courses가 빈 목록)
    cached: bool                          # 저장돼 있던 것을 그대로 줌 (False면 이번 요청에서 만듦)
    stored: bool                          # 저장했는지 (세트를 DB에 붙이지 못하면 만들기만 하고 False)
    # 로그인한 학생의 기록 (user_roadmaps). 손님이거나 기록하지 못했으면 둘 다 null
    roadmap_hash: str | None = None              # PUT /students/me/roadmaps/{hash}/courses에 씀
    selected_courses: list[str] | None = None    # 고른 과목의 학수번호, 고친 적 없으면 null (전체 선택)
