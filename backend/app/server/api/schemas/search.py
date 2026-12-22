"""검색 API 요청·응답 형태"""
from pydantic import BaseModel, Field


class SearchContextModel(BaseModel):
    """이전 대화 값: 응답의 context를 다음 요청에 그대로 넣으면 "3학년은요?" 같은 이어 묻기가 됨"""
    intent: str | None = None
    job: str | None = None
    year: int | None = None
    term: int | None = None
    track: str | None = None
    course: str | None = None
    duty: str | None = None


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=300, description="질문 (예: 웹 개발자 2학년 때 뭐 들어?)")
    context: SearchContextModel | None = None


class TextPart(BaseModel):
    t: str
    em: bool = False   # 강조 (프론트 mocks/searchAnswers.json의 text 형식과 같음)


class CardOut(BaseModel):
    type: str          # semester_courses, roadmap, roadmap_building, track_courses, course_info, job_list, job_info, duty_info, program_list, choice
    data: dict


class SourceOut(BaseModel):
    kind: str          # db, graph, web
    title: str
    url: str


class SearchResponse(BaseModel):
    answer: str                       # 설명 문장 (근거 답변은 [1] 번호 포함)
    text: list[TextPart]              # answer를 강조 단위로 나눈 것 (화면에 바로 쓰는 형태)
    highlights: list[str]             # 답변에서 강조할 단어
    cards: list[CardOut]
    follow_ups: list[str]             # 이어서 물어보기
    sources: list[SourceOut]          # 근거 답변의 [1], [2] 순서와 같음
    route: str                        # db, graph, graph_web, web, llm(AI 일반 지식), none
    context: SearchContextModel         # 다음 요청에 그대로 넣을 값
    timings: dict[str, int]           # 단계별 걸린 시간 (ms)
    inherited: dict = Field(default_factory=dict)   # 앞 질문에서 이어받은 값 (예: {"job": "웹 개발자"}), 화면에 "앞 질문의 ○○ 기준"으로 알림
