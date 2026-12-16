"""CRAG 근거 → 과목-직무 연결 레코드로 변환"""
import logging

from app.server.domain.models import Course, CourseJobLink, Job
from app.crag.interfaces import LLM
from app.crag.models import Document, Source

logger = logging.getLogger(__name__)


# ======================================================================
# LLMLinkExtractor (interfaces.LinkExtractor 구현)
#   - CRAG가 모은 근거를 LLM에게 보여주고, 과목과 관련된 직무를 JSON으로 받음
#   - LLM이 지어내지 못하게 막는 검증 규칙
#       * 직무는 정해진 직무 목록 안에서만 인정 (없으면 버림)
#       * NCS 능력단위는 그 직무가 요구하는 목록 안에서만 인정 (없으면 None)
#       * 근거 번호가 없거나 범위를 벗어나면 버림
#       * 관련도가 min_relevance 미만이면 버림
#   - 출처 결정
#       * 근거가 전부 그래프 → source="graph", status="verified"
#       * 웹 근거가 하나라도 있음 → source="web", status="candidate"
# ======================================================================
class LLMLinkExtractor:
    PROMPT = (
        '아래 근거만 사용해서 과목 "{course}"과 관련된 직무를 골라.\n'
        "- 직무는 반드시 이 목록에서만 고를 것: {jobs}\n"
        "- NCS 능력단위는 이 목록에서만 고르고, 해당 없으면 null: {units}\n"
        "- 근거에 없는 연결은 만들지 말 것\n"
        "- relevance는 0~1, evidence는 근거로 쓴 번호 목록\n\n"
        "근거:\n{context}\n\n"
        '형식: {{"links": [{{"job": "직무명", "ncs_unit": "능력단위 또는 null", '
        '"relevance": 0.0, "evidence": [1]}}]}}'
    )

    def __init__(
        self,
        llm: LLM,
        jobs: list[Job],
        job_units: dict[str, list[str]],
        min_relevance: float = 0.3,
    ):
        self._llm = llm
        self._jobs = {j.name: j for j in jobs}
        self._job_units = job_units
        self._min_relevance = min_relevance

    # ------------------------------------------------------------------
    # 과목 1개의 근거 → 연결 레코드 목록
    # ------------------------------------------------------------------
    def extract(self, course: Course, docs: list[Document]) -> list[CourseJobLink]:
        logger.info("[변환] %s: 근거 %d개 → LLM에게 직무 선택 요청", course.name, len(docs))
        if not docs:
            logger.info("    근거가 없어서 LLM 호출 없이 연결 0개")
            return []
        all_units = sorted({u for units in self._job_units.values() for u in units})
        result = self._llm.chat_json(self.PROMPT.format(
            course=course.name,
            jobs=", ".join(self._jobs),
            units=", ".join(all_units),
            context=self._format_docs(docs),
        ))

        items = result.get("links", [])
        logger.info("    LLM 응답 항목 %d개", len(items))
        links: dict[str, CourseJobLink] = {}
        for item in items:
            link = self._validate(course, docs, item)
            if link is None:
                continue
            old = links.get(link.job_id)
            if old is None or link.relevance > old.relevance:   # 직무당 1개만 (점수 높은 쪽)
                links[link.job_id] = link
        logger.info("    결과: 연결 %d개", len(links))
        return list(links.values())

    # ------------------------------------------------------------------
    # LLM이 준 항목 1개 검증 → 통과하면 CourseJobLink, 아니면 None
    # ------------------------------------------------------------------
    def _validate(self, course: Course, docs: list[Document], item: dict) -> CourseJobLink | None:
        if not isinstance(item, dict):
            logger.info("    형식이 틀려서 버림: %s", item)
            return None
        job = self._jobs.get(item.get("job"))
        if job is None:
            logger.info("    목록에 없는 직무라서 버림: %s", item.get("job"))
            return None

        try:
            relevance = min(max(float(item.get("relevance", 0)), 0.0), 1.0)
        except (TypeError, ValueError):
            logger.info("    관련도가 숫자가 아니라서 버림: %s", item.get("relevance"))
            return None
        if relevance < self._min_relevance:
            logger.info("    관련도 %.2f < %.2f 라서 버림: %s", relevance, self._min_relevance, job.name)
            return None

        evidence = [
            docs[i - 1] for i in item.get("evidence") or []
            if isinstance(i, int) and 1 <= i <= len(docs)
        ]
        if not evidence:
            logger.info("    근거 번호가 없어서 버림: %s - %s", course.name, job.name)
            return None

        unit = item.get("ncs_unit")
        if unit not in self._job_units.get(job.id, []):
            if unit is not None:
                logger.info("    능력단위 '%s'는 %s 목록에 없어서 null 처리", unit, job.name)
            unit = None

        from_web = any(d.source is Source.WEB for d in evidence)
        logger.info(
            "    채택: %s / 능력단위 %s / 관련도 %.2f / 출처 %s",
            job.name, unit, relevance, "web" if from_web else "graph",
        )
        return CourseJobLink(
            course_id=course.id,
            job_id=job.id,
            ncs_unit=unit,
            relevance=relevance,
            source="web" if from_web else "graph",
            status="candidate" if from_web else "verified",
        )

    @staticmethod
    def _format_docs(docs: list[Document]) -> str:
        return "\n".join(
            f"[{i}] ({'그래프' if d.source is Source.GRAPH else '웹'}) {d.content}"
            for i, d in enumerate(docs, 1)
        )
