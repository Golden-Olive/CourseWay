"""배치 인터페이스 (Strategy 패턴)

JobRoadmapBuilder는 아래 인터페이스만 알고, 실제 구현은 밖에서 넣어줌 (의존성 주입)
- CourseFinder      : [A] 직무 → 관련 과목 후보 (그래프 먼저, 없으면 LLM)
- EvidenceCollector : [B-1] 과목 질문 → CRAG 근거 (CRAGPipeline)
- LinkExtractor     : [B-2] 근거 → 과목-직무 연결 레코드 (LLMLinkExtractor)
저장은 app.server의 RoadmapRepository를 그대로 사용 (API와 같은 저장소)
"""
from typing import Protocol

from app.crag.models import CRAGEvidence, Document
from app.server.domain.models import Course, CourseJobLink, Job


# ======================================================================
# [A] 직무 → 관련 과목 후보
# ======================================================================
class CourseFinder(Protocol):
    def find_courses(self, job: Job) -> list[Course]: ...


# ======================================================================
# [B-1] 질문 → 근거 (CRAGPipeline.collect_evidence와 같은 모양)
# ======================================================================
class EvidenceCollector(Protocol):
    def collect_evidence(self, question: str) -> CRAGEvidence: ...


# ======================================================================
# [B-2] 과목 + 근거 → 과목-직무 연결 레코드 목록
# ======================================================================
class LinkExtractor(Protocol):
    def extract(self, course: Course, docs: list[Document]) -> list[CourseJobLink]: ...
