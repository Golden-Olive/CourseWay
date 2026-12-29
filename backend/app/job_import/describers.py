"""Strategy + Decorator: 직업 분야 설명을 어떻게 얻을지.

- OpenAIFieldDescriber      LLM 한 번 호출로 넘겨받은 분야 전부의 설명을 만든다
- ReuseExistingFieldDescriber  DB에 이미 있는 설명은 그대로 쓰고, 빠진 분야만 안쪽 describer에 맡긴다
- NullFieldDescriber        아무것도 만들지 않는다(--no-llm, --dry-run)
"""
import json
import sys
import time
from typing import Protocol

from app.helpers.env import get_api_key, llm_params, require_judge_model

from .records import JobFieldRecord

DESCRIPTION_MAX = 200   # job_fields.description VARCHAR(200)
MAX_ATTEMPTS = 3

SYSTEM_PROMPT = f"""너는 대학생에게 직업 분야를 소개하는 진로 안내 문구를 쓴다.
사용자가 NCS 대분류(분야)와 그 분야에 속한 중분류 목록을 주면, 분야마다 소개 문구를 쓴다.

규칙:
- 한국어 한두 문장, 공백 포함 {DESCRIPTION_MAX}자 이내.
- 주어진 중분류 내용을 근거로 그 분야에서 어떤 일을 하는지 쓴다. 목록에 없는 내용은 지어내지 않는다.
- 중분류 이름을 나열만 하지 말고 자연스러운 문장으로 쓴다.
- 존댓말이 아닌 '~하는 분야' 같은 명사형 끝맺음을 쓴다.

출력은 JSON 객체 하나: {{"descriptions": {{"<slug>": "<설명>", ...}}}}. 받은 slug마다 정확히 하나씩."""


class FieldDescriber(Protocol):
    def describe(self, fields: list[JobFieldRecord]) -> dict[str, str | None]: ...


class NullFieldDescriber:
    def describe(self, fields):
        return {f.slug: None for f in fields}


class OpenAIFieldDescriber:
    """분야 목록을 한 번에 보내고 {slug: 설명}을 받는다. 형식이 틀리면 최대 3번까지 다시 부른다."""

    def __init__(self, model=None, api_key=None):
        self.model = model or require_judge_model()
        key = api_key or get_api_key()
        if not key:
            print("OPENAI_API_KEY가 없습니다. backend/.env에 OPENAI_API_KEY=... 를 넣거나 --no-llm으로 실행해 주세요.")
            sys.exit(1)
        import openai
        self._openai = openai
        self.client = openai.OpenAI(api_key=key)
        self.calls = 0

    def describe(self, fields):
        if not fields:
            return {}
        prompt = "\n".join(
            f"- slug={f.slug} | 분야={f.name} | 중분류: {', '.join(f.middle_names) or '(없음)'}" for f in fields)
        retry_errors = tuple(getattr(self._openai, n) for n in
                             ("RateLimitError", "APIConnectionError", "APITimeoutError", "InternalServerError")
                             if hasattr(self._openai, n))
        last_error = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                self.calls += 1
                res = self.client.chat.completions.create(
                    model=self.model, **llm_params(self.model, 0), response_format={"type": "json_object"},
                    messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}])
                return self._parse(res.choices[0].message.content, fields)
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) + retry_errors as e:
                last_error = e
                print(f"  분야 설명 생성 실패({type(e).__name__}: {e}), 재시도 {attempt}/{MAX_ATTEMPTS}", flush=True)
                time.sleep(2 * attempt)
        raise RuntimeError(f"분야 설명을 {MAX_ATTEMPTS}번 시도했지만 만들지 못했습니다: {last_error}")

    @staticmethod
    def _parse(content, fields):
        got = json.loads(content)["descriptions"]
        out = {}
        for f in fields:
            text = (got.get(f.slug) or "").strip()
            if not text:
                raise ValueError(f"{f.slug}({f.name}) 설명 없음")
            if len(text) > DESCRIPTION_MAX:
                raise ValueError(f"{f.slug}({f.name}) 설명이 {len(text)}자로 {DESCRIPTION_MAX}자 초과")
            out[f.slug] = text
        return out


class ReuseExistingFieldDescriber:
    """DB를 캐시로 쓴다. slug·이름이 같고 설명이 있는 분야는 재사용, 나머지만 inner에 넘긴다."""

    def __init__(self, inner: FieldDescriber, existing: dict[str, tuple[str, str | None]]):
        self.inner = inner
        self.existing = existing   # slug → (name, description)
        self.reused = 0
        self.generated = 0

    def describe(self, fields):
        out, todo = {}, []
        for f in fields:
            name, desc = self.existing.get(f.slug, (None, None))
            if desc and name == f.name:
                out[f.slug] = desc
            else:
                todo.append(f)
        self.reused = len(out)
        new = self.inner.describe(todo) if todo else {}
        self.generated = sum(1 for v in new.values() if v)
        out.update(new)
        return out
