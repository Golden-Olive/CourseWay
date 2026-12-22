"""지식그래프 읽기 (Repository 패턴)

CRAG 그래프 검색(app/crag/graph_retriever.py)과 배치([A] 직업 → 직무, [B] 직무 → 과목 후보)가
이 저장소 하나를 같이 씀 → 그래프 파일을 한 번만 읽음

그래프 구조: 직업 -[IN_SEGMENT]-> 직무(세분류) -[INCLUDES]-> 능력단위 <-[COVERS]- 과목

- 팀원 그래프 결과를 이 순서로 찾아서 처음 있는 것을 읽음
    1. backend/output/export/        (전체 그래프: python -m app.graph.run_all)
    2. backend/output/export/sample/ (시험 그래프: python -m app.graph.run_all --test)
  둘 다 없으면 오류 (그래프를 먼저 만들어야 함)
- 그래프 형식을 GraphNode, GraphEdge로 바꿔서 담음 → 쓰는 쪽은 파일 형식을 모름
"""
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.repositories.graph_files import read_rows, table_path

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_EXPORT_DIR = BACKEND_DIR / "output" / "export"
EXPORT_DIRS = [DEFAULT_EXPORT_DIR, DEFAULT_EXPORT_DIR / "sample"]   # 전체 → 시험 순서


# ======================================================================
# 노드 종류와 관계 이름 (팀원 export 이름을 이 이름으로 바꿔서 씀)
# ======================================================================
class NodeType:
    COURSE = "Course"
    JOB = "Job"
    UNIT = "CompetencyUnit"
    ELEMENT = "CompetencyElement"
    SEGMENT = "NcsSegment"
    TRACK = "Track"                # 전공 트랙 (교양 구분·외부 과정도 이 종류로 읽음)
    DEPARTMENT = "Department"      # 학부 / 학부묶음


class Rel:
    REQUIRES = "REQUIRES"          # 직업 → 능력단위
    COVERS = "COVERS"              # 과목 → 능력단위
    COVERS_ELEMENT = "COVERS_ELEMENT"  # 과목 → 능력단위요소
    HAS_ELEMENT = "HAS_ELEMENT"    # 능력단위 → 능력단위요소
    INCLUDES = "INCLUDES"          # 세분류 → 능력단위
    IN_SEGMENT = "IN_SEGMENT"      # 직업 → 세분류
    IN_TRACK = "IN_TRACK"          # 과목 → 트랙 (교양 구분·외부 과정 포함)
    HAS_TRACK = "HAS_TRACK"        # 학부 → 트랙


# 필수로 보는 이수구분 (그래프 course_track·course_liberal·course_external의 isu_type)
REQUIRED_ISU_TYPES = {"전필", "교필"}

# 팀원 export 형식 → 위 이름으로 바꾸는 표
EXPORT_NODE_TYPES = {
    "course": NodeType.COURSE, "job": NodeType.JOB, "unit": NodeType.UNIT,
    "element": NodeType.ELEMENT, "segment": NodeType.SEGMENT, "track": NodeType.TRACK,
    "liberal_area": NodeType.TRACK, "external_program": NodeType.TRACK, "department": NodeType.DEPARTMENT,
}
EXPORT_RELS = {
    "job_unit": Rel.REQUIRES, "course_unit": Rel.COVERS, "course_element": Rel.COVERS_ELEMENT,
    "unit_element": Rel.HAS_ELEMENT, "segment_unit": Rel.INCLUDES,
    "job_segment": Rel.IN_SEGMENT, "course_track": Rel.IN_TRACK,
    "course_liberal": Rel.IN_TRACK, "course_external": Rel.IN_TRACK, "dept_track": Rel.HAS_TRACK,
}


# ======================================================================
# 그래프 데이터 구조
# ======================================================================
@dataclass(frozen=True)
class GraphNode:
    id: str
    type: str
    name: str
    description: str = ""          # 과목 설명 (없으면 빈 문자열)
    semester: str = ""             # 과목 학기 (그래프에 있을 때만)


@dataclass(frozen=True)
class GraphEdge:
    src: str
    rel: str
    dst: str
    props: dict = field(default_factory=dict, compare=False, hash=False)   # 관계 속성 (weight, isu_type 등)


# ======================================================================
# 그래프 저장소 인터페이스
# ======================================================================
class GraphRepository(Protocol):
    def get_node(self, node_id: str) -> GraphNode:
        """id로 노드 1개"""

    def match_nodes(self, text: str) -> set[str]:
        """문장에 이름이 나오는 노드 id 목록 (정확한 이름 우선, 없으면 비슷한 이름)"""

    def edges_touching(self, node_ids: set[str]) -> list[GraphEdge]:
        """노드들에 붙어 있는 관계 전부"""

    def duties_of_job(self, job_name: str) -> list[tuple[str, str]]:
        """직업 → 직무(세분류) 목록 [(직무 코드, 직무 이름)] (IN_SEGMENT)"""

    def duties_of_required_units(self, job_name: str) -> list[tuple[str, str]]:
        """직업이 요구하는 능력단위가 속한 직무 목록 (직업 -REQUIRES-> 능력단위 <-INCLUDES- 직무)"""

    def jobs_of_duty(self, duty_code: str) -> list[str]:
        """직무 → 직업 이름 (직업 -IN_SEGMENT-> 직무, 또는 직업이 요구하는 능력단위가 이 직무에 속함) — 위 두 함수의 반대 방향"""

    def units_of_duty(self, duty_code: str) -> list[str]:
        """직무에 속한 능력단위 이름 목록 (INCLUDES)"""

    def course_codes_of_duty(self, duty_code: str) -> set[str]:
        """직무 → 능력단위 ← 과목 경로로 닿는 과목 코드(학수번호)"""

    def course_weight_of_duty(self, duty_code: str, course_code: str) -> float:
        """과목이 직무에 기여하는 정도: 직무에 속한 능력단위의 과목 weight 합 (최대 1, DB duty_courses.weight)"""

    def job_duty_relevance(self, job_name: str, duty_code: str) -> float | None:
        """직업이 요구하는 능력단위 중 이 직무에 속한 비율 × 100 (DB job_duties.relevance_score)"""

    def required_course_codes(self) -> set[str]:
        """이수구분이 필수(전필, 교필)인 과목 코드 (트랙 중 하나라도 필수면 포함)"""

    def job_links_of_course(self, course_code: str) -> list[tuple[str, str, str, str, float]]:
        """과목 → 능력단위 ← 직무 ← 직업 (직업 선택 쪽 [A]·[B] 경로를 거꾸로)
        [(직업 코드, 직업 이름, 직무 코드, 직무 이름, 과목의 직무 기여도 0~1)]"""


# ======================================================================
# 메모리 그래프 저장소 (파일을 읽어서 메모리에 담아 둠)
# ======================================================================
@dataclass(eq=False)
class InMemoryGraphRepository:
    nodes: dict[str, GraphNode]
    edges: list[GraphEdge]
    source: str = ""
    _out: dict[str, list[GraphEdge]] = field(default_factory=dict, repr=False)
    _in: dict[str, list[GraphEdge]] = field(default_factory=dict, repr=False)

    def __post_init__(self):
        for e in self.edges:
            self._out.setdefault(e.src, []).append(e)
            self._in.setdefault(e.dst, []).append(e)
        # 직무 코드 → 노드 id (예: "20010705" → "segment:20010705")
        self._duty_ids = {
            nid.split(":", 1)[-1]: nid for nid, n in self.nodes.items() if n.type == NodeType.SEGMENT
        }
        logger.info("[그래프] %s 읽음 (노드 %d, 관계 %d)", self.source, len(self.nodes), len(self.edges))

    def get_node(self, node_id: str) -> GraphNode:
        return self.nodes[node_id]

    # ------------------------------------------------------------------
    # 문장에 나온 노드 찾기 (정확한 이름 → 비슷한 이름 순서)
    #   1. 이름 전체(공백 무시)가 문장에 그대로 있는 노드 → 있으면 이것만 사용
    #      - 같은 종류끼리 비교해서, 더 긴 이름 안에 포함된 짧은 이름은 뺌
    #        예: "온디바이스 인공지능 실습 과목..." → 과목 "온디바이스 인공지능 실습"만
    #            (과목 "인공지능"은 더 긴 과목 이름 안에 포함돼서 뺌)
    #      - 종류가 다르면 빼지 않음
    #        예: 직무 "구매관리"는 능력단위 "구매관리 계획 수립" 안에 있어도 남김
    #   2. 하나도 없으면 이름의 첫 단어(2글자 이상)가 문장에 있는 노드
    #      예: "백엔드 개발자" → "백엔드"
    #   - 능력단위요소는 수가 많고 이름이 비슷해서 매칭에서 뺌 (이웃으로는 나옴)
    # ------------------------------------------------------------------
    def match_nodes(self, text: str) -> set[str]:
        q = text.replace(" ", "")
        candidates = [(nid, n) for nid, n in self.nodes.items() if n.type != NodeType.ELEMENT and n.name]

        exact = [(nid, n.type, n.name.replace(" ", "")) for nid, n in candidates if n.name.replace(" ", "") in q]
        if exact:
            return self._drop_contained(exact)

        return {
            nid for nid, n in candidates
            if len(n.name.split()[0]) >= 2 and n.name.split()[0] in q
        }

    @staticmethod
    def _drop_contained(matches: list[tuple[str, str, str]]) -> set[str]:
        return {
            nid for nid, t, full in matches
            if not any(t == t2 and full != o and full in o for _, t2, o in matches)
        }

    def edges_touching(self, node_ids: set[str]) -> list[GraphEdge]:
        seen, result = set(), []
        for nid in node_ids:
            for e in self._out.get(nid, []) + self._in.get(nid, []):
                if id(e) not in seen:
                    seen.add(id(e))
                    result.append(e)
        return result

    # ------------------------------------------------------------------
    # 직업·직무 탐색 (배치 [A], [B]에서 사용)
    # ------------------------------------------------------------------
    def _job_ids(self, job_name: str) -> list[str]:
        return [nid for nid, n in self.nodes.items() if n.type == NodeType.JOB and n.name == job_name]

    def _as_duties(self, duty_node_ids) -> list[tuple[str, str]]:
        return sorted({(nid.split(":", 1)[-1], self.nodes[nid].name) for nid in duty_node_ids})

    def duties_of_job(self, job_name: str) -> list[tuple[str, str]]:
        return self._as_duties(
            e.dst for j in self._job_ids(job_name) for e in self._out.get(j, []) if e.rel == Rel.IN_SEGMENT
        )

    def duties_of_required_units(self, job_name: str) -> list[tuple[str, str]]:
        units = {e.dst for j in self._job_ids(job_name) for e in self._out.get(j, []) if e.rel == Rel.REQUIRES}
        return self._as_duties(
            e.src for u in units for e in self._in.get(u, []) if e.rel == Rel.INCLUDES
        )

    def jobs_of_duty(self, duty_code: str) -> list[str]:
        nid = self._duty_ids.get(duty_code)
        if not nid:
            return []
        direct = {e.src for e in self._in.get(nid, []) if e.rel == Rel.IN_SEGMENT}
        by_unit = {e.src for u in self._unit_ids_of_duty(duty_code) for e in self._in.get(u, []) if e.rel == Rel.REQUIRES}
        return sorted({self.nodes[j].name for j in direct | by_unit if j in self.nodes})

    def _unit_ids_of_duty(self, duty_code: str) -> list[str]:
        nid = self._duty_ids.get(duty_code)
        return [e.dst for e in self._out.get(nid, []) if e.rel == Rel.INCLUDES] if nid else []

    def units_of_duty(self, duty_code: str) -> list[str]:
        return sorted({self.nodes[u].name for u in self._unit_ids_of_duty(duty_code)})

    def course_codes_of_duty(self, duty_code: str) -> set[str]:
        return {
            e.src.split(":", 1)[-1]
            for u in self._unit_ids_of_duty(duty_code) for e in self._in.get(u, []) if e.rel == Rel.COVERS
        }

    # ------------------------------------------------------------------
    # 과목 → 직무 기여도 (DB duty_courses.weight)
    #   - 팀원 그래프의 과목 → 능력단위 weight(0~1)를 직무에 속한 능력단위만 모아서 더함
    #   - 1을 넘으면 1 (DB 범위 0 초과 ~ 1 이하)
    # ------------------------------------------------------------------
    def course_weight_of_duty(self, duty_code: str, course_code: str) -> float:
        units = set(self._unit_ids_of_duty(duty_code))
        total = sum(
            float(e.props.get("weight") or 0)
            for e in self._out.get(f"course:{course_code}", [])
            if e.rel == Rel.COVERS and e.dst in units
        )
        return round(min(total, 1.0), 4)

    # ------------------------------------------------------------------
    # 직업 → 직무 연관 점수 (DB job_duties.relevance_score, 0~100)
    #   - 직업이 요구하는 능력단위 중 이 직무에 속한 비율 × 100
    #   - 직업이 요구하는 능력단위가 없으면 None
    # ------------------------------------------------------------------
    def job_duty_relevance(self, job_name: str, duty_code: str) -> float | None:
        required = {e.dst for j in self._job_ids(job_name) for e in self._out.get(j, []) if e.rel == Rel.REQUIRES}
        if not required:
            return None
        in_duty = required & set(self._unit_ids_of_duty(duty_code))
        return round(len(in_duty) / len(required) * 100, 2)

    # ------------------------------------------------------------------
    # 필수 과목 (그래프 과목 → 트랙 관계의 isu_type)
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # 과목 → 직업 (트랙 선택 → 직업 추천에서 사용, LLM 없음)
    #   - 과목 -COVERS-> 능력단위 <-INCLUDES- 직무 <-IN_SEGMENT- 직업
    #   - 기여도 = 그 직무에 속한 능력단위의 과목 weight 합 (최대 1, course_weight_of_duty와 같은 값)
    # ------------------------------------------------------------------
    def job_links_of_course(self, course_code: str) -> list[tuple[str, str, str, str, float]]:
        by_duty: dict[str, float] = {}
        for e in self._out.get(f"course:{course_code}", []):
            if e.rel != Rel.COVERS:
                continue
            for inc in self._in.get(e.dst, []):
                if inc.rel == Rel.INCLUDES:
                    by_duty[inc.src] = by_duty.get(inc.src, 0.0) + float(e.props.get("weight") or 0)
        out = []
        for duty_id, weight in by_duty.items():
            if weight <= 0:
                continue
            for seg in self._in.get(duty_id, []):
                if seg.rel == Rel.IN_SEGMENT and seg.src in self.nodes:
                    out.append((seg.src.split(":", 1)[-1], self.nodes[seg.src].name, duty_id.split(":", 1)[-1],
                                self.nodes[duty_id].name, round(min(weight, 1.0), 4)))
        return sorted(out)

    def required_course_codes(self) -> set[str]:
        return {
            e.src.split(":", 1)[-1]
            for e in self.edges if e.rel == Rel.IN_TRACK and e.props.get("isu_type") in REQUIRED_ISU_TYPES
        }


# ======================================================================
# 읽기 함수
# ======================================================================
def load_export_graph(export_dir: Path = DEFAULT_EXPORT_DIR) -> InMemoryGraphRepository:
    """팀원 그래프 결과 (app/graph/export.py가 만든 nodes, edges: parquet 우선, 없으면 jsonl)
    - 노드: {type, key, properties}     → id는 "종류:키" (예: course:V012345)
    - 엣지: {type, source_type, source, target_type, target, properties}
    """
    export_dir = Path(export_dir)
    nodes = {}
    for r in read_rows(export_dir / "nodes"):
        props = r.get("properties", {})
        nid = f"{r['type']}:{r['key']}"
        nodes[nid] = GraphNode(
            id=nid,
            type=EXPORT_NODE_TYPES.get(r["type"], r["type"]),
            name=props.get("name", ""),
            description=props.get("overview") or props.get("goal") or "",
        )
    edges = [
        GraphEdge(
            src=f"{r['source_type']}:{r['source']}",
            rel=EXPORT_RELS.get(r["type"], r["type"].upper()),
            dst=f"{r['target_type']}:{r['target']}",
            props=r.get("properties") or {},
        )
        for r in read_rows(export_dir / "edges")
    ]
    files = ", ".join(table_path(export_dir / n).name for n in ("nodes", "edges"))
    return InMemoryGraphRepository(nodes, edges, source=f"{export_dir.name}/{files}")


# ======================================================================
# 서버·배치·CRAG가 쓰는 그래프 (한 번만 읽어서 공유)
#   - 팀원 전체 그래프 → 팀원 시험 그래프 순서, 둘 다 없으면 오류
# ======================================================================
@lru_cache
def get_graph() -> InMemoryGraphRepository:
    for folder in EXPORT_DIRS:
        if table_path(folder / "nodes") and table_path(folder / "edges"):
            return load_export_graph(folder)
    raise FileNotFoundError(
        f"그래프 결과가 없습니다: {DEFAULT_EXPORT_DIR} "
        "(backend에서 python -m app.graph.run_all 로 그래프를 먼저 만드세요)"
    )
