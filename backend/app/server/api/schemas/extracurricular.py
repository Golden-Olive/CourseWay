"""비교과 추천 API 응답 (프론트 extracurricularApi.js에 적힌 모양 그대로, 이름은 camelCase)"""
from pydantic import BaseModel, Field


class StudentTermOut(BaseModel):
    year: int = Field(description="학년 (1~4)")
    semester: int = Field(description="학기 (1 또는 2)")
    label: str = Field(description="화면에 쓰는 이름 (예: 2학년 2학기)")


class ProgramOut(BaseModel):
    id: int
    title: str
    point: int
    done: bool = Field(description="로그인한 학생이 이수했는지 (로그인 안 했으면 false)")
    type: str = Field(description="프로그램 유형 (학습역량강화 등)")
    summary: str
    applyEnd: str | None = Field(None, description="신청 마감, 한국 시간 YYYY-MM-DDTHH:mm")
    runStart: str | None = None
    runEnd: str | None = None
    url: str
    score: float = Field(description="이 직업 기준 추천 점수 (0~1, 높은 순으로 정렬됨)")
    term: str | None = Field(None, description="달력 학기 (제목 앞 [YYYY-N학기]에서, 예: 2026-2, 접두가 없으면 null)")
    studentTerm: StudentTermOut | None = Field(None, description="이 학생 기준 학기 (손님이거나 계산할 수 없으면 null)")


class DoneProgramOut(BaseModel):
    id: int | None = Field(None, description="비교과 프로그램 번호 (비교과 목록에 같은 이름이 없으면 null)")
    title: str = Field(description="프로그램 이름")
    point: int = Field(description="받은 포인트")
    end: str | None = Field(None, description="참여 종료일 YYYY-MM-DD")
    type: str | None = Field(None, description="프로그램 유형 (학습역량강화 등, 비교과 목록에 연결된 것만)")
    summary: str | None = Field(None, description="프로그램 요약 (비교과 목록에 연결된 것만)")
    runStart: str | None = Field(None, description="운영 시작, 한국 시간 YYYY-MM-DDTHH:mm (비교과 목록에 연결된 것만)")
    runEnd: str | None = Field(None, description="운영 종료, 한국 시간 YYYY-MM-DDTHH:mm (비교과 목록에 연결된 것만)")
    term: str | None = Field(None, description="달력 학기 (제목 앞 [YYYY-N학기]에서, 예: 2025-2, 접두가 없으면 null)")
    studentTerm: StudentTermOut | None = Field(None, description="이 학생 기준 학기 (계산할 수 없으면 null)")


class AbilityOut(BaseModel):
    id: str = Field(description="직업공통능력 영역 코드")
    name: str = Field(description="영역 이름 (디지털능력 등)")
    score: float = Field(description="이 직업에서 이 영역의 점수 (0~1)")
    competency: str = Field(description="영역 점수를 정한 하위능력")
    reason: str = Field(description="그 하위능력이 이 직업에 필요한 이유")
    programs: list[ProgramOut]


class ExtracurricularResponse(BaseModel):
    job: str
    total: int = Field(description="취득 비교과 점수 (이수 완료 포인트 합, 로그인 안 했으면 0)")
    goal: int = Field(description="목표 비교과 점수 (졸업 기준)")
    doneCount: int = Field(description="이수 완료한 비교과 수 (추천 목록에 없는 것도 포함, 로그인 안 했으면 0)")
    donePrograms: list[DoneProgramOut] = Field(description="이수 완료한 비교과 목록 (학생 기록 순서, 로그인 안 했으면 빈 배열)")
    abilities: list[AbilityOut]

    model_config = {"json_schema_extra": {"example": {
        "job": "인공지능 개발자", "total": 40, "goal": 800, "doneCount": 2,
        "donePrograms": [{"id": None, "title": "신입생 오리엔테이션", "point": 20, "end": "2026-06-21"},
                         {"id": 14019, "title": "D-School", "point": 20, "end": "2026-06-21"}],
        "abilities": [{"id": "0007", "name": "디지털능력", "score": 0.95, "competency": "디지털활용능력",
                       "reason": "AI 모델 개발과 데이터 처리에 디지털 도구를 늘 써요.",
                       "programs": [{"id": 14019, "title": "D-School", "point": 30, "done": False,
                                     "type": "학습역량강화", "summary": "요약", "applyEnd": "2026-12-31T09:00",
                                     "runStart": "2026-08-31T09:00", "runEnd": "2026-12-31T09:00",
                                     "url": "https://hsportal.hansung.ac.kr/ko/program/all/view/14019",
                                     "score": 0.855}]}],
    }}}
