"""질문 이해 (LLM 1번): 질문 종류 + 직업·학년·학기·트랙·과목 뽑기"""
import json
import logging
from dataclasses import asdict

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
        "- school_info: 학교 제도·규정 (졸업 학점, 복수전공, 휴학, 장학금 등)\n"
        "- knowledge: 그 밖의 개념·비교·진로 설명 (예: 백엔드와 프론트엔드 차이)\n"
        "값:\n"
        "- job: 직업 이름, year: 학년 1~4, term: 학기 1~2, track: 트랙 이름, course: 과목 이름, duty: 직무 이름\n"
        "- interest: job_finder일 때 관심사 한 줄 요약\n"
        "- 질문에 없으면 null. 단, 이전 대화 값이 있고 질문이 이어지는 말이면(예: \"3학년은요?\") "
        "빠진 값과 intent를 이전 값에서 이어받을 것\n\n"
        "이전 대화 값: {context}\n"
        "질문: {question}\n"
        '형식: {{"intent": "...", "job": null, "year": null, "term": null, "track": null, "course": null, "duty": null, "interest": null}}'
    )

    def __init__(self, llm: LLM):
        self._llm = llm

    def parse(self, question: str, context: SearchContext) -> SearchQuery:
        ctx = {k: v for k, v in asdict(context).items() if v is not None}
        try:
            r = self._llm.chat_json(self.PROMPT.format(context=json.dumps(ctx, ensure_ascii=False) or "{}", question=question))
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
        )
