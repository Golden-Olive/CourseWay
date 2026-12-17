"""[B] 직무 1개 → 관련 과목 연결 추출 (근거 수집 + 레코드 변환)

- DutyLinker             : [B-1] 근거 수집 → [B-2] 근거를 연결 레코드로 변환
- GraphEvidenceCollector : CRAG 없이 그래프 근거만 모으는 수집기 (평가·보정 없음)
- CRAG로 모을 때는 CRAGPipeline이 수집기 역할 (켜고 끄기는 app/batch/config.py)
"""
import logging

from app.crag.interfaces import Retriever
from app.crag.models import CRAGEvidence
from app.domain.models import Duty, DutyCourseLink

from .interfaces import EvidenceCollector, LinkExtractor

logger = logging.getLogger(__name__)


# ======================================================================
# DutyLinker
#   - [B-1] 근거 수집 → [B-2] 근거를 연결 레코드로 변환
#   - 수집기는 밖에서 넣어줌: CRAGPipeline(CRAG) 또는 GraphEvidenceCollector(그래프만)
#   - 실패하면 예외를 그대로 올림 (호출하는 쪽에서 실패로 기록)
# ======================================================================
class DutyLinker:
    QUESTION = "{duty} 직무에 필요한 과목과 NCS 능력단위는?"

    def __init__(self, collector: EvidenceCollector, extractor: LinkExtractor):
        self._collector = collector
        self._extractor = extractor

    def link(self, duty: Duty) -> list[DutyCourseLink]:
        return self.link_with_evidence(duty)[0]

    def link_with_evidence(self, duty: Duty) -> tuple[list[DutyCourseLink], CRAGEvidence]:
        """연결 레코드 + 근거 (근거는 결과 파일에 남기려고 같이 돌려줌, DB에는 저장 안 함)"""
        logger.info("    [B-1] 근거 수집 (%s)", type(self._collector).__name__)
        evidence = self._collector.collect_evidence(self.QUESTION.format(duty=duty.name))
        action = evidence.action.name if evidence.action else "없음(그래프만)"
        logger.info("        판정 %s, 근거 %d개", action, len(evidence.documents))
        logger.info("    [B-2] 근거 → 연결 레코드")
        return self._extractor.extract(duty, evidence.documents), evidence


# ======================================================================
# GraphEvidenceCollector (interfaces.EvidenceCollector 구현)
#   - 그래프 검색 결과를 그대로 근거로 씀 (평가·판정·웹 보정 없음, LLM 호출 0번)
# ======================================================================
class GraphEvidenceCollector:
    def __init__(self, retriever: Retriever):
        self._retriever = retriever

    def collect_evidence(self, question: str) -> CRAGEvidence:
        docs = self._retriever.retrieve(question)
        logger.info("        [그래프만] 근거 %d개 (평가 없이 사용)", len(docs))
        return CRAGEvidence(action=None, documents=docs)
