"""임베딩 (글 → 숫자 벡터): 뜻이 비슷한 말을 찾는 데 씀

- Embedder 인터페이스만 알면 되므로, 나중에 로컬 모델(KURE-v1 등)로 바꿀 때 이 파일에 구현체만 추가
- 기본: OpenAI text-embedding-3-small (백만 토큰당 $0.02), 차원을 512로 줄여 씀
- 색인(index_build.py)을 만들 때와 질문을 찾을 때 같은 모델·차원이어야 함 (색인 파일에 기록해 두고 비교)
"""
import logging
from typing import Protocol

from app.helpers.env import get_api_key

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "text-embedding-3-small"
DEFAULT_DIMENSIONS = 512
BATCH = 256


class Embedder(Protocol):
    model: str
    dimensions: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIEmbedder:
    def __init__(self, model: str = DEFAULT_MODEL, dimensions: int = DEFAULT_DIMENSIONS, api_key: str | None = None):
        from openai import OpenAI
        key = api_key or get_api_key()
        if not key:
            raise RuntimeError("backend/.env에 OPENAI_API_KEY를 설정하세요")
        self._client = OpenAI(api_key=key)
        self.model = model
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            res = self._client.embeddings.create(model=self.model, input=texts[i:i + BATCH], dimensions=self.dimensions)
            out.extend(d.embedding for d in sorted(res.data, key=lambda d: d.index))
        return out
