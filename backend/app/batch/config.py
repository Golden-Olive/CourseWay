"""배치 설정 (켜고 끄는 스위치 모음)"""
from dataclasses import dataclass
from enum import Enum


# ======================================================================
# 근거를 모으는 방식 ([A], [B] 공통)
#   - GRAPH : 그래프 탐색만 (평가·보정 없음)
#   - CRAG  : 그래프 탐색 결과를 CRAG처럼 평가 → 판정 → 보정
# ======================================================================
class RetrievalMode(str, Enum):
    GRAPH = "graph"
    CRAG = "crag"


# ======================================================================
# 배치 설정 (여기만 바꾸면 배치·실시간 분석 모두 바뀜)
#   - duty_finder : [A] 직업 → 직무
#       GRAPH: 그래프의 직업 → 직무, 없으면 직업이 요구하는 능력단위의 직무
#       CRAG : 후보 직무마다 LLM 점수 → 낮은 건 버림 → 부족하면 능력단위 기준 직무로 보충
#   - duty_linker : [B] 직무 → 관련 과목
#       GRAPH: 그래프 근거만 모아서 LLM이 과목을 고름
#       CRAG : 근거마다 LLM 점수 → 판정 → 부족하면 웹 검색으로 보충 → LLM이 과목을 고름
# ======================================================================
@dataclass(frozen=True)
class BatchConfig:
    duty_finder: RetrievalMode = RetrievalMode.GRAPH
    duty_linker: RetrievalMode = RetrievalMode.CRAG


BATCH_CONFIG = BatchConfig()
