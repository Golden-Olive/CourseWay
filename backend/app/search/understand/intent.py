"""질문 이해 (LLM 1번): 질문 종류 + 질문에 직접 나온 직업·학년·학기·트랙·과목 뽑기
- 이전 대화 값을 이어받을지는 여기서 정하지 않음 (context.py, 코드 규칙)
"""
import logging

from app.crag.interfaces import LLM

from ..models import SearchContext, SearchQuery, Intent

logger = logging.getLogger(__name__)


def _int(value, low: int, high: int) -> int | None:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if low <= n <= high else None


def _str(value) -> str | None:
    if value in (None, "", "null"):
        return None
    return str(value).strip() or None


class IntentParser:
    PROMPT = (
        "한성대학교 학생의 진로·수강 질문을 분류하고 값을 뽑는다.\n"
        "종류(intent):\n"
        "- semester_courses: 어떤 직업을 목표로 특정 학년·학기에 들을 과목 (예: 웹 개발자 2학년 때 뭐 들어?)\n"
        "- roadmap: 어떤 직업의 전체 로드맵, 4년 계획\n"
        "- track_courses: 특정 트랙의 과목 (예: 웹공학 트랙 필수 과목)\n"
        "- course_info: 특정 과목 정보, 언제 듣는지, 선수 과목 (예: 캡스톤디자인 언제 들어요?)\n"
        "- job_finder: 하고 싶은 일·관심사에 맞는 직업 찾기 (예: 게임 만들고 싶어)\n"
        "- job_info: 특정 직업이 하는 일, 필요한 직무·역량 (예: 인공지능 개발자는 무슨 일 해?)\n"
        "- duty_info: NCS 직무(세분류)의 내용, 배우는 것, 관련 과목·직업 (예: 응용SW엔지니어링 직무는 뭐 배워?)\n"
        "- extracurricular: 비교과 프로그램 추천·찾기 (예: 개발자 준비에 도움 되는 비교과, 지금 신청할 수 있는 비교과, 포인트 많이 주는 비교과)\n"
        "- school_info: 학교 제도·규정 (졸업 학점, 복수전공, 휴학, 장학금 등)\n"
        "- knowledge: 그 밖의 개념·비교·진로 설명 (예: 백엔드와 프론트엔드 차이)\n"
        "값:\n"
        "- job: 직업 이름, year: 학년 1~4, term: 학기 1~2, track: 트랙 이름, course: 과목 이름, duty: 직무 이름\n"
        "- interest: job_finder일 때 관심사 한 줄 요약\n"
        "- 값은 이 질문에 직접 나온 말만 뽑을 것. 없으면 null (이전 대화에서 가져오지 말 것, 그건 따로 처리함)\n"
        "- 과목·직업 이름은 질문에 나온 그대로 쓸 것 (줄임말이면 줄임말 그대로, 예: 캡디, OS). 앞에 다른 말을 붙이거나 바꾸지 말 것\n"
        "- follow_up: 앞 질문 없이는 뜻이 안 통하는 이어지는 말이면 true (예: \"3학년은요?\", \"선수과목은?\", \"그럼 2학기는?\"). "
        "새 과목·직업·트랙 이름을 직접 말했으면 false\n"
        "- intent는 이번 질문만 보고 정할 것 (이전 질문 종류를 따르지 말 것)\n\n"
        "질문: {question}\n"
        '형식: {{"intent": "...", "job": null, "year": null, "term": null, "track": null, "course": null, "duty": null, "interest": null, "follow_up": false}}'
    )

    def __init__(self, llm: LLM):
        self._llm = llm

    def parse(self, question: str, context: SearchContext) -> SearchQuery:
        try:
            r = self._llm.chat_json(self.PROMPT.format(question=question))
        except Exception as e:
            logger.warning("    [검색] 질문 이해 실패 → knowledge로 처리 (%s)", e)
            r = {}
        try:
            intent = Intent(r.get("intent"))
        except ValueError:
            intent = Intent.KNOWLEDGE
        return SearchQuery(
            question=question,
            intent=intent,
            job=_str(r.get("job")),
            year=_int(r.get("year"), 1, 4),
            term=_int(r.get("term"), 1, 2),
            track=_str(r.get("track")),
            course=_str(r.get("course")),
            duty=_str(r.get("duty")),
            interest=_str(r.get("interest")),
            follow_up=str(r.get("follow_up")).lower() == "true",
        )
