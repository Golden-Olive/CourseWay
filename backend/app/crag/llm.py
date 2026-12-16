"""LLM 구현체 (OpenAI)"""
import json
import os
import re

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI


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
#   - API 키는 인자로 받거나, 없으면 .env의 LLM_API_KEY 사용
#   - 키가 없으면 객체를 만들 때 바로 오류 (실행 도중에 터지지 않게)
#   - GPT-5 계열은 temperature를 지원하지 않는 모델이 있어서 넣지 않음
# ======================================================================
class OpenAILLM:
    def __init__(self, model: str, api_key: str | None = None):
        load_dotenv(find_dotenv())
        key = api_key or os.getenv("LLM_API_KEY")
        if not key:
            raise RuntimeError(".env에 LLM_API_KEY를 설정하세요")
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
        return res.choices[0].message.content or ""

    def chat_json(self, prompt: str) -> dict:
        return parse_json_object(
            self.chat(prompt, system="Respond with a single JSON object only.")
        )
