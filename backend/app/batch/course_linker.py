"""[B] 과목 1개 → 관련 직무 연결 추출 (CRAG 근거 수집 + 레코드 변환)"""
import logging

from app.server.domain.models import Course, CourseJobLink

from .interfaces import EvidenceCollector, LinkExtractor

logger = logging.getLogger(__name__)


# ======================================================================
# CourseLinker
#   - [B-1] CRAG로 근거 수집 → [B-2] 근거를 연결 레코드로 변환
#   - 실패하면 예외를 그대로 올림 (호출하는 쪽에서 실패로 기록)
# ======================================================================
class CourseLinker:
    QUESTION = "{course} 과목과 관련된 직무와 NCS 능력단위는?"

    def __init__(self, collector: EvidenceCollector, extractor: LinkExtractor):
        self._collector = collector
        self._extractor = extractor

    def link(self, course: Course) -> list[CourseJobLink]:
        logger.info("    [B-1] CRAG 근거 수집")
        evidence = self._collector.collect_evidence(self.QUESTION.format(course=course.name))
        logger.info("        판정 %s, 근거 %d개", evidence.action.name, len(evidence.documents))
        logger.info("    [B-2] 근거 → 연결 레코드")
        return self._extractor.extract(course, evidence.documents)
