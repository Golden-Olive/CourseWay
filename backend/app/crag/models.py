"""데이터 구조 (dataclass + Enum)"""
from dataclasses import dataclass, replace
from enum import Enum


# ======================================================================
# 근거 출처
#   - 문자열 대신 Enum을 써서 오타가 나면 바로 오류가 나게 함
# ======================================================================
class Source(str, Enum):
    GRAPH = "graph"
    WEB = "web"


# ======================================================================
# CRAG 판정 (논문의 Correct / Ambiguous / Incorrect)
# ======================================================================
class Action(str, Enum):
    CORRECT = "correct"
    AMBIGUOUS = "ambiguous"
    INCORRECT = "incorrect"


# ======================================================================
# 근거 하나
#   - frozen=True: 만든 뒤에는 값을 바꿀 수 없음 (원본 보호)
#   - 점수를 붙일 때는 with_score로 새 객체를 만들어서 반환
# ======================================================================
@dataclass(frozen=True)
class Document:
    source: Source
    content: str
    url: str = ""
    score: float | None = None

    def with_score(self, score: float) -> "Document":
        return replace(self, score=score)


# ======================================================================
# 근거 수집 결과 (답변 생성 전 단계까지)
#   - 배치 스크립트처럼 글 답변이 필요 없을 때 사용
#   - action: CRAG 판정 (CRAG 없이 그래프만 쓴 경우 None)
# ======================================================================
@dataclass(frozen=True)
class CRAGEvidence:
    action: Action | None
    documents: list[Document]
    web_query: str | None = None


# ======================================================================
# 파이프라인 실행 결과
# ======================================================================
@dataclass(frozen=True)
class CRAGResult:
    action: Action
    documents: list[Document]
    answer: str
    web_query: str | None = None
