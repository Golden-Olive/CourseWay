"""그래프 검색기

그래프 데이터는 app/repositories/graph_repository.py의 그래프 저장소에서 받음
(팀원 그래프 결과: output/export/, 없으면 output/export/sample/)
이 파일은 "질문 → 관련 관계를 문장으로" 바꾸는 일만 함
"""
from app.repositories.graph_repository import GraphEdge, GraphRepository, NodeType, Rel

from .models import Document, Source

# 근거 순서: 직업-능력단위, 과목-능력단위 관계를 먼저 (top_k 안에 들어가게)
REL_PRIORITY = {Rel.REQUIRES: 0, Rel.COVERS: 1}


# ======================================================================
# GraphRetriever (interfaces.Retriever 구현)
#   - 생성자로 그래프 저장소를 받음 (의존성 주입)
#   - retrieve: 질문에 나온 노드를 찾고 관계를 문장으로 반환
#       * 직무 질문 → 직무 중심 근거 (_duty_docs)   ← 배치 [B]가 쓰는 경로
#       * 과목 질문 → 과목 중심 근거 (_course_docs)
#       * 그 외 질문 → 2-hop까지의 관계 (_expand → _edges_to_docs)
# ======================================================================
class GraphRetriever:
    def __init__(self, graph: GraphRepository, top_k: int = 12):
        self._graph = graph
        self._top_k = top_k

    def retrieve(self, query: str) -> list[Document]:
        matched = self._graph.match_nodes(query)
        duties = [nid for nid in matched if self._graph.get_node(nid).type == NodeType.SEGMENT]
        courses = [nid for nid in matched if self._graph.get_node(nid).type == NodeType.COURSE]
        if duties:
            docs = self._duty_docs(duties)
            matched = set(duties)
        elif courses:
            docs = self._course_docs(courses)
        else:
            docs = self._edges_to_docs(self._expand(matched))
        docs += self._course_descriptions(matched)
        return docs[: self._top_k]

    # ------------------------------------------------------------------
    # 0-1. 직무 질문용 근거 ("이 직무에 필요한 과목은?")
    #    - 능력단위 1개당 문장 1개: 직무 → 능력단위 ← 그 능력단위를 다루는 과목
    #        (NcsSegment) 직무 -[INCLUDES]-> (CompetencyUnit) 능력단위 <-[COVERS]- (Course) 과목1, 과목2
    #    - 순서: 과목이 붙은 능력단위 먼저 → 과목이 없는 능력단위는 뒤에
    # ------------------------------------------------------------------
    def _duty_docs(self, duties: list[str]) -> list[Document]:
        paired, unpaired = [], []
        for d in duties:
            duty = self._graph.get_node(d)
            includes = [e for e in self._graph.edges_touching({d}) if e.rel == Rel.INCLUDES and e.src == d]
            for inc in includes:
                unit = self._graph.get_node(inc.dst)
                courses = sorted(
                    self._graph.get_node(e.src).name
                    for e in self._graph.edges_touching({inc.dst})
                    if e.rel == Rel.COVERS and e.dst == inc.dst
                )
                text = f"({duty.type}) {duty.name} -[{Rel.INCLUDES}]-> ({unit.type}) {unit.name}"
                if courses:
                    paired.append(f"{text} <-[{Rel.COVERS}]- ({NodeType.COURSE}) {', '.join(courses)}")
                else:
                    unpaired.append(text)
        return [Document(source=Source.GRAPH, content=t) for t in paired + unpaired]

    # ------------------------------------------------------------------
    # 0-2. 과목 질문용 근거 ("이 과목과 관련된 직무는?")
    #    - 능력단위 1개당 문장 1개: 과목 → 능력단위 ← 그 능력단위를 요구하는 직업
    #        (Course) 과목 -[COVERS]-> (CompetencyUnit) 능력단위 <-[REQUIRES]- (Job) 직업1, 직업2
    #      → 과목과 직업의 연결이 한 문장 안에 있어서 top_k에서 짝이 잘리지 않음
    #    - 순서: 직업이 붙은 능력단위 먼저 → 직업이 없는 능력단위는 뒤에
    #    - 다른 과목이 같은 능력단위를 다룬다는 관계는 넣지 않음 (관련 직무 찾기에 필요 없음)
    # ------------------------------------------------------------------
    def _course_docs(self, courses: list[str]) -> list[Document]:
        paired, unpaired = [], []
        for c in courses:
            course = self._graph.get_node(c)
            covers = [e for e in self._graph.edges_touching({c}) if e.rel == Rel.COVERS and e.src == c]
            for cover in covers:
                unit = self._graph.get_node(cover.dst)
                jobs = sorted(
                    self._graph.get_node(e.src).name
                    for e in self._graph.edges_touching({cover.dst})
                    if e.rel == Rel.REQUIRES and e.dst == cover.dst
                )
                text = f"({course.type}) {course.name} -[{Rel.COVERS}]-> ({unit.type}) {unit.name}"
                if jobs:
                    paired.append(f"{text} <-[{Rel.REQUIRES}]- ({NodeType.JOB}) {', '.join(jobs)}")
                else:
                    unpaired.append(text)
        return [Document(source=Source.GRAPH, content=t) for t in paired + unpaired]

    # ------------------------------------------------------------------
    # 1. 매칭된 노드 + 바로 이웃한 노드까지 범위 확장
    #    (이 범위에 걸린 관계를 가져오므로 결과적으로 2-hop)
    #    예: 직무 → 능력단위 ← 과목
    # ------------------------------------------------------------------
    def _expand(self, matched: set[str]) -> set[str]:
        hop1 = {nid for e in self._graph.edges_touching(matched) for nid in (e.src, e.dst)}
        return matched | hop1

    # ------------------------------------------------------------------
    # 2. 범위 안의 관계를 "(타입) 이름 -[관계]-> (타입) 이름" 문장으로 변환
    # ------------------------------------------------------------------
    def _edges_to_docs(self, scope: set[str]) -> list[Document]:
        edges = sorted(self._graph.edges_touching(scope), key=lambda e: REL_PRIORITY.get(e.rel, 9))
        return [Document(source=Source.GRAPH, content=self._sentence(e)) for e in edges]

    def _sentence(self, e: GraphEdge) -> str:
        a, b = self._graph.get_node(e.src), self._graph.get_node(e.dst)
        return f"({a.type}) {a.name} -[{e.rel}]-> ({b.type}) {b.name}"

    # ------------------------------------------------------------------
    # 3. 매칭된 과목의 설명도 근거로 추가
    # ------------------------------------------------------------------
    def _course_descriptions(self, matched: set[str]) -> list[Document]:
        docs = []
        for nid in matched:
            n = self._graph.get_node(nid)
            if n.type != NodeType.COURSE or not n.description:
                continue
            semester = f" ({n.semester}학기)" if n.semester else ""
            docs.append(Document(source=Source.GRAPH, content=f"과목 {n.name}{semester}: {n.description}"))
        return docs
