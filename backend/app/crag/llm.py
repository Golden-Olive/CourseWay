"""LLM 구현체 (OpenAI)"""
import json
import logging
import re

from openai import OpenAI

from app.helpers.env import get_api_key

logger = logging.getLogger(__name__)


# ======================================================================
# LLM 응답에서 JSON 객체만 꺼내기
#   - 코드블록(```json ... ```)으로 감싸서 와도 처리
#   - 파싱에 실패하면 빈 dict 반환
# ======================================================================
def parse_json_object(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


# ======================================================================
# OpenAILLM (interfaces.LLM 구현)
#   - API 키는 인자로 받거나, 없으면 OPENAI_API_KEY 사용
#     (팀원 그래프 코드와 같은 방식: 환경변수 → backend/.env → 루트 .env 순서로 찾음)
#   - 키가 없으면 객체를 만들 때 바로 오류 (실행 도중에 터지지 않게)
#   - GPT-5 계열은 temperature를 지원하지 않는 모델이 있어서 넣지 않음
# ======================================================================
class OpenAILLM:
    def __init__(self, model: str, api_key: str | None = None):
        key = api_key or get_api_key()
        if not key:
            raise RuntimeError("backend/.env에 OPENAI_API_KEY를 설정하세요")
        self._client = OpenAI(api_key=key)
        self._model = model

    def chat(self, prompt: str, system: str = "You are a helpful assistant.") -> str:
        res = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        )
        choice = res.choices[0]
        if not choice.message.content:
            logger.warning("    [LLM] 답이 비어 있음 (finish_reason=%s)", choice.finish_reason)
        return choice.message.content or ""

    # ------------------------------------------------------------------
    # JSON으로 받기: JSON을 못 꺼내면 원문 앞부분을 로그에 남기고 빈 dict
    # ------------------------------------------------------------------
    def chat_json(self, prompt: str) -> dict:
        text = self.chat(prompt, system="Respond with a single JSON object only.")
        result = parse_json_object(text)
        if not result and text:
            logger.warning("    [LLM] JSON을 못 읽음. 원문 앞부분: %s", text[:300].replace("\n", " "))
        return result
