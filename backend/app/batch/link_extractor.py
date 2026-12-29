"""[B-2] CRAG 근거 → 직무-과목 연결 레코드로 변환"""
import json
import logging

from app.crag.interfaces import LLM
from app.crag.models import Document, Source
from app.domain.models import Course, Duty, DutyCourseLink
from app.repositories.graph_repository import GraphRepository

logger = logging.getLogger(__name__)


# ======================================================================
# LLMLinkExtractor (interfaces.LinkExtractor 구현)
#   - CRAG가 모은 근거를 LLM에게 보여주고, 직무에 필요한 과목을 JSON으로 받음
#   - 과목 후보: 그래프에서 이 직무와 이어진 과목 (이름도 그래프 과목 노드에서 읽음, DB는 안 읽음)
#   - LLM 관련도는 고를지 말지 거르는 데만 쓰고,
#     저장하는 기여도(weight)는 그래프 값 (직무에 속한 능력단위의 과목 weight 합, DB 설계 기준)
#   - LLM이 지어내지 못하게 막는 검증 규칙
#       * 과목은 후보 목록 안에서만 인정 (없으면 버림)
#       * NCS 능력단위는 이 직무에 속한 목록 안에서만 인정 (없으면 None)
#       * 근거 번호가 없거나 범위를 벗어나면 버림
#       * 관련도가 min_relevance 미만이면 버림
#       * 같은 과목이 여러 번 나오면 처음 나온 것 하나만 남김 (기여도는 과목·직무마다 하나라서 같음)
#       * 그래프 기여도가 0이면 버림 (DB weight는 0 초과)
#   - 출처 결정
#       * 근거가 전부 그래프 → source="graph", status="verified"
#       * 웹 근거가 하나라도 있음 → source="web", status="candidate"
# ======================================================================
class LLMLinkExtractor:
    PROMPT = (
        '아래 근거만 사용해서 NCS 직무 "{duty}"에 필요한 과목을 골라.\n'
        "- 과목은 반드시 이 목록에서만 고를 것: {courses}\n"
        "- NCS 능력단위는 이 목록에서만 고르고, 해당 없으면 null: {units}\n"
        "- 근거에 없는 연결은 만들지 말 것\n"
        "- relevance는 0~1 (이 과목이 직무에 얼마나 직접 필요한지), evidence는 근거로 쓴 번호 목록\n\n"
        "근거:\n{context}\n\n"
        '형식: {{"links": [{{"course": "과목명", "ncs_unit": "능력단위 또는 null", '
        '"relevance": 0.0, "evidence": [1]}}]}}'
    )

    def __init__(self, llm: LLM, graph: GraphRepository, min_relevance: float = 0.3, supplementer=None):
        self._llm = llm
        self._graph = graph
        self._min_relevance = min_relevance
        self._supplementer = supplementer      # 과목이 0개인 직무 보충 (없으면 0개 그대로)

    # ------------------------------------------------------------------
    # 직무 1개의 근거 → 연결 레코드 목록
    # ------------------------------------------------------------------
    def extract(self, duty: Duty, docs: list[Document]) -> list[DutyCourseLink]:
        if self._supplementer is None:
            return self._extract_from_graph(duty, docs)
        if self._graph.course_codes_of_duty(duty.id):
            links = self._extract_from_graph(duty, docs)
            if links:
                return links
        logger.info("    [%s] 그래프 방식으로 과목 0개 → 직무 설명으로 보충", duty.name)
        return self._supplementer.links(duty.id, duty.name)

    def _extract_from_graph(self, duty: Duty, docs: list[Document]) -> list[DutyCourseLink]:
        tag = f"[{duty.name}]"
        if not docs:
            logger.info("    %s 근거가 없어서 LLM 호출 없이 연결 0개", tag)
            return []
        codes = self._graph.course_codes_of_duty(duty.id)
        courses = {}
        for code in sorted(codes):
            node = self._graph.get_node(f"course:{code}")
            courses.setdefault(node.name, Course(id=code, name=node.name, semester=node.semester))
        units = self._graph.units_of_duty(duty.id)
        if not courses:
            logger.info("    %s 그래프에 과목 후보가 없어서 연결 0개", tag)
            return []
        logger.info("    %s 과목 후보 %d개, 근거 %d개 → LLM에게 과목 선택 요청", tag, len(courses), len(docs))

        result = self._llm.chat_json(self.PROMPT.format(
            duty=duty.name,
            courses=", ".join(courses),
            units=", ".join(units),
            context=self._format_docs(docs),
        ))
        logger.info("    LLM 응답: %s", json.dumps(result, ensure_ascii=False)[:500])
        if "links" not in result:
            logger.warning("    LLM 응답에 links가 없음 (형식이 다르거나 JSON을 못 읽음)")
        items = result.get("links") or []

        links: dict[str, DutyCourseLink] = {}
        for item in items:
            link = self._validate(duty, courses, units, docs, item)
            if link is None:
                continue
            if link.course_id in links:
                logger.info("    %s 같은 과목이라 하나로 합침: %s (처음 나온 것만 남김)", tag, item.get("course"))
                continue
            links[link.course_id] = link
        logger.info("    %s 결과: 과목 %d개 (LLM 항목 %d개 중)", tag, len(links), len(items))
        return list(links.values())

    # ------------------------------------------------------------------
    # LLM이 준 항목 1개 검증 → 통과하면 DutyCourseLink, 아니면 None
    # ------------------------------------------------------------------
    def _validate(
        self, duty: Duty, courses: dict[str, Course], units: list[str], docs: list[Document], item: dict
    ) -> DutyCourseLink | None:
        tag = f"[{duty.name}]"
        if not isinstance(item, dict):
            logger.info("    %s 형식이 틀려서 버림: %s", tag, item)
            return None
        course = courses.get(item.get("course"))
        if course is None:
            logger.info("    %s 후보에 없는 과목이라서 버림: %s", tag, item.get("course"))
            return None

        try:
            relevance = min(max(float(item.get("relevance", 0)), 0.0), 1.0)
        except (TypeError, ValueError):
            logger.info("    %s 관련도가 숫자가 아니라서 버림: %s", tag, item.get("relevance"))
            return None
        if relevance < self._min_relevance:
            logger.info("    %s 관련도 %.2f < %.2f 라서 버림: %s", tag, relevance, self._min_relevance, course.name)
            return None

        evidence = [
            docs[i - 1] for i in item.get("evidence") or []
            if isinstance(i, int) and 1 <= i <= len(docs)
        ]
        if not evidence:
            logger.info("    %s 근거 번호가 없어서 버림: %s", tag, course.name)
            return None

        unit = item.get("ncs_unit")
        if unit not in units:
            if unit is not None:
                logger.info("    %s 능력단위 '%s'는 이 직무 목록에 없어서 null 처리", tag, unit)
            unit = None

        weight = self._graph.course_weight_of_duty(duty.id, course.id)
        if weight <= 0:
            logger.info("    %s 그래프 기여도가 0이라서 버림: %s", tag, course.name)
            return None

        from_web = any(d.source is Source.WEB for d in evidence)
        logger.info(
            "    %s 채택: %s ← %s (LLM 관련도 %.2f, 그래프 기여도 %.4f, %s)",
            tag, course.name, unit or "능력단위 없음", relevance, weight, "web" if from_web else "graph",
        )
        return DutyCourseLink(
            duty_id=duty.id,
            course_id=course.id,
            weight=weight,
            ncs_unit=unit,
            source="web" if from_web else "graph",
            status="candidate" if from_web else "verified",
        )

    @staticmethod
    def _format_docs(docs: list[Document]) -> str:
        return "\n".join(
            f"[{i}] ({'그래프' if d.source is Source.GRAPH else '웹'}) {d.content}"
            for i, d in enumerate(docs, 1)
        )
