"""그래프 검색기 (샘플 JSON 그래프)

나중에 Neo4j로 바꿀 때는 이 파일을 고치지 말고
Neo4jRetriever 클래스를 새로 만들어서 run.py에서 바꿔 끼우면 됨
"""
import json
from pathlib import Path

from .models import Document, Source

DEFAULT_GRAPH_PATH = Path(__file__).parent / "sample_graph.json"


# ======================================================================
# SampleGraphRetriever (interfaces.Retriever 구현)
#   - 생성할 때 JSON 그래프를 한 번만 읽어둠
#   - retrieve: 질문에 나온 노드를 찾고 2-hop까지의 관계를 문장으로 반환
# ======================================================================
class SampleGraphRetriever:
    def __init__(self, graph_path: Path = DEFAULT_GRAPH_PATH, top_k: int = 12):
        data = json.loads(Path(graph_path).read_text(encoding="utf-8"))
        self._nodes = {n["id"]: n for n in data["nodes"]}
        self._edges = data["edges"]
        self._top_k = top_k

    def retrieve(self, query: str) -> list[Document]:
        matched = self._match_nodes(query)
        scope = self._expand(matched)
        docs = self._edges_to_docs(scope) + self._course_descriptions(matched)
        return docs[: self._top_k]

    # ------------------------------------------------------------------
    # 1. 질문에 노드 이름 전체(공백 무시)나 이름의 첫 단어가 있으면 매칭
    #    예: "백엔드 개발자" → "백엔드개발자" 또는 "백엔드"
    # ------------------------------------------------------------------
    def _match_nodes(self, query: str) -> set[str]:
        q = query.replace(" ", "")
        matched = set()
        for nid, n in self._nodes.items():
            full = n["name"].replace(" ", "")
            first = n["name"].split()[0]
            if full in q or (len(first) >= 2 and first in q):
                matched.add(nid)
        return matched

    # ------------------------------------------------------------------
    # 2. 매칭된 노드 + 바로 이웃한 노드까지 범위 확장
    #    (이 범위에 걸린 관계를 가져오므로 결과적으로 2-hop)
    #    예: 직무 → 능력단위 ← 과목
    # ------------------------------------------------------------------
    def _expand(self, matched: set[str]) -> set[str]:
        hop1 = {e["to"] for e in self._edges if e["from"] in matched} | \
               {e["from"] for e in self._edges if e["to"] in matched}
        return matched | hop1

    # ------------------------------------------------------------------
    # 3. 범위 안의 관계를 "(타입) 이름 -[관계]-> (타입) 이름" 문장으로 변환
    # ------------------------------------------------------------------
    def _edges_to_docs(self, scope: set[str]) -> list[Document]:
        docs = []
        for e in self._edges:
            if e["from"] in scope or e["to"] in scope:
                a, b = self._nodes[e["from"]], self._nodes[e["to"]]
                docs.append(Document(
                    source=Source.GRAPH,
                    content=f"({a['type']}) {a['name']} -[{e['rel']}]-> ({b['type']}) {b['name']}",
                ))
        return docs

    # ------------------------------------------------------------------
    # 4. 매칭된 과목의 설명도 근거로 추가
    # ------------------------------------------------------------------
    def _course_descriptions(self, matched: set[str]) -> list[Document]:
        courses = [self._nodes[nid] for nid in matched if self._nodes[nid]["type"] == "Course"]
        return [
            Document(
                source=Source.GRAPH,
                content=f"과목 {n['name']} ({n['semester']}학기): {n['desc']}",
            )
            for n in courses
        ]
