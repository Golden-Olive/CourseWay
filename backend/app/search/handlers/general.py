"""마지막 단계 (AI 일반 지식): 앞 단계(DB, 지식그래프, 웹)가 모두 못 찾았을 때 어떻게든 답을 냄

- 여기서는 LLM을 부르지 않고 "일반 지식으로 답하라"는 표시만 돌려줌 → 실제 답은 answer/writer.py가 씀 (LLM 1번)
- 학교 자료가 아니므로 답변 앞에 안내 문장을 코드가 붙임 (writer.py의 GENERAL_NOTICE)
- 한성대 과목·학기·규정은 지어내지 말라고 프롬프트에서 막음
- 답변 쓰기가 실패하면 예전처럼 "확인된 정보가 없어요"
"""
from ..models import HandlerResult, Route, SearchQuery

NOT_FOUND = "확인된 정보가 없어요. 직업 이름이나 과목 이름을 넣어서 다시 물어봐 주세요."


class GeneralKnowledgeHandler:
    def handle(self, query: SearchQuery) -> HandlerResult:
        return HandlerResult(route=Route.LLM, general=True, fallback_answer=NOT_FOUND)
