"""배치 인터페이스 (Strategy 패턴)

JobRoadmapBuilder는 아래 인터페이스만 알고, 실제 구현은 밖에서 넣어줌 (의존성 주입)
- DutyFinder        : [A] 직업 → 직무 목록 (그래프, 또는 CRAG로 평가·보정)
- EvidenceCollector : [B-1] 직무 질문 → 근거 (CRAGPipeline 또는 그래프만)
- LinkExtractor     : [B-2] 직무 + 근거 → 직무-과목 연결 레코드 (LLMLinkExtractor)
저장은 app/repositories의 RoadmapRepository를 사용 (API와 같은 저장소)
"""
from typing import Protocol

from app.crag.models import CRAGEvidence, Document
from app.domain.models import Duty, DutyCourseLink, Job


# ======================================================================
# [A] 직업 → 직무 목록
# ======================================================================
class DutyFinder(Protocol):
    def find_duties(self, job: Job) -> list[Duty]: ...


# ======================================================================
# [B-1] 질문 → 근거 (CRAGPipeline.collect_evidence와 같은 모양)
# ======================================================================
class EvidenceCollector(Protocol):
    def collect_evidence(self, question: str) -> CRAGEvidence: ...


# ======================================================================
# [B-2] 직무 + 근거 → 직무-과목 연결 레코드 목록
# ======================================================================
class LinkExtractor(Protocol):
    def extract(self, duty: Duty, docs: list[Document]) -> list[DutyCourseLink]: ...
