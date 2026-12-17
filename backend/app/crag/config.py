"""설정값 모음"""
from dataclasses import dataclass


# ======================================================================
# CRAG 설정
#   - upper / lower : 판정 기준 점수
#       * upper 이상인 근거가 하나라도 있으면  → CORRECT
#       * 모든 근거가 lower 미만이면          → INCORRECT
#       * 그 사이                              → AMBIGUOUS
#   - graph_top_k     : 그래프에서 가져올 근거 최대 개수
#   - web_max_results : 웹 검색 결과 최대 개수
#   - llm_model       : 사용할 OpenAI 모델
# ======================================================================
@dataclass(frozen=True)
class CRAGConfig:
    upper: float = 0.7
    lower: float = 0.3
    graph_top_k: int = 12
    web_max_results: int = 5
    llm_model: str = "gpt-5.6-luna"

    def __post_init__(self):
        if not 0 <= self.lower < self.upper <= 1:
            raise ValueError("0 <= lower < upper <= 1 이어야 합니다")
