"""[A] 직무 → 관련 과목 후보 찾기

- GraphCourseFinder    : 지식그래프 경로(직무 → 능력단위 ← 과목)로 찾기, LLM 비용 0
- LLMCourseFinder      : 그래프에 없을 때, LLM이 전체 과목 목록 안에서만 고르기
- FallbackCourseFinder : 앞의 것이 비면 다음 것으로 (그래프 → LLM 순서)
"""
import json
import logging
from pathlib import Path

from app.crag.graph_retriever import DEFAULT_GRAPH_PATH
from app.crag.interfaces import LLM
from app.server.domain.models import Course, Job
from app.server.repositories.roadmap_repository import RoadmapRepository

from .interfaces import CourseFinder

logger = logging.getLogger(__name__)


# ======================================================================
# GraphCourseFinder
#   - 그래프에서 직무 이름과 같은 Job 노드를 찾고
#     Job -REQUIRES→ 능력단위 ←COVERS- 과목 경로의 과목 이름을 모음
#   - 그 이름을 교육과정(저장소)의 과목과 맞춰서 반환
# ======================================================================
class GraphCourseFinder:
    def __init__(self, repo: RoadmapRepository, graph_path: Path = DEFAULT_GRAPH_PATH):
        data = json.loads(Path(graph_path).read_text(encoding="utf-8"))
        self._nodes = {n["id"]: n for n in data["nodes"]}
        self._edges = data["edges"]
        self._repo = repo

    def find_courses(self, job: Job) -> list[Course]:
        job_ids = {nid for nid, n in self._nodes.items() if n["type"] == "Job" and n["name"] == job.name}
        units = {e["to"] for e in self._edges if e["rel"] == "REQUIRES" and e["from"] in job_ids}
        names = {
            self._nodes[e["from"]]["name"]
            for e in self._edges if e["rel"] == "COVERS" and e["to"] in units
        }
        courses = [c for c in self._repo.list_courses() if c.name in names]
        logger.info("  [A] 그래프로 과목 후보 찾기 → %d개 %s", len(courses), [c.name for c in courses])
        return courses


# ======================================================================
# LLMCourseFinder
#   - LLM에게 직무와 전체 과목 이름 목록을 주고 관련 과목만 고르게 함 (호출 1번)
#   - 목록에 없는 과목 이름은 버림 (지어내기 방지)
# ======================================================================
class LLMCourseFinder:
    PROMPT = (
        '직무 "{job}"과 관련된 교과목을 아래 목록에서만 골라.\n'
        "목록: {courses}\n"
        '형식: {{"courses": ["과목명", ...]}}'
    )

    def __init__(self, llm: LLM, repo: RoadmapRepository):
        self._llm = llm
        self._repo = repo

    def find_courses(self, job: Job) -> list[Course]:
        all_courses = self._repo.list_courses()
        result = self._llm.chat_json(self.PROMPT.format(
            job=job.name, courses=", ".join(c.name for c in all_courses),
        ))
        picked = set(result.get("courses") or [])
        courses = [c for c in all_courses if c.name in picked]
        unknown = picked - {c.name for c in courses}
        if unknown:
            logger.info("    목록에 없는 과목이라서 버림: %s", sorted(unknown))
        logger.info("  [A] LLM으로 과목 후보 찾기 → %d개 %s", len(courses), [c.name for c in courses])
        return courses


# ======================================================================
# FallbackCourseFinder
#   - 등록된 순서대로 시도하고, 결과가 처음으로 나오는 것을 사용
# ======================================================================
class FallbackCourseFinder:
    def __init__(self, *finders: CourseFinder):
        self._finders = finders

    def find_courses(self, job: Job) -> list[Course]:
        for finder in self._finders:
            courses = finder.find_courses(job)
            if courses:
                return courses
            logger.info("    %s 결과 없음 → 다음 방법으로", type(finder).__name__)
        return []
