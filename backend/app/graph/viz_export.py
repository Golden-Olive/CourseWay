"""개발용 그래프 뷰어(backend/tools/graph_viewer)가 읽는 graph.json을 만든다.

입력 파일은 읽기만 한다(인덱싱 중이어도 실행 가능).
  - nodes/*.parquet, edges/*.parquet             : 두 그래프의 뼈대
  - edges/course_element.parquet (judge 결과)    : 통합 엣지(과목→요소). 없으면 work/judge_cache.jsonl의 2점 이상을 임시로 씀
  - edges/course_unit.parquet (aggregate 결과)   : 통합 엣지(과목→능력단위). 없으면 위 과목→요소에서 같은 식으로 임시 계산
  - work/judge_cache.jsonl                     : 0~1점(탈락) 후보. 뷰어의 '탈락 후보' 토글로만 보임

출력: output/viz/graph.json
  nodes    : 노드 목록(element 제외). id는 "종류:키" (종류가 달라도 키가 겹칠 수 있음, 예: track M020 / course M020005)
  elements : {능력단위코드: [[요소키, 요소명], ...]}  뷰어에서 unit을 펼칠 때만 그림
  edges    : 그래프 내부 엣지와 과목→능력단위 통합 엣지
  bridge_el: 과목→요소 통합 엣지(점수·유사도·근거), 탈락 후보 포함(rejected=true)

실행(backend/ 에서):
  python -m app.graph.viz_export

전체 결과 파일(course_element, course_unit, judge_cache)이 있으면 그걸 우선 읽고,
없으면 같은 이름의 _test 파일을 대신 읽는다(뷰어 좌측 정보에 '시험 결과 표시 중'이 뜸).
"""
import json
from collections import Counter, defaultdict
from datetime import datetime

from .aggregate import HIGH
from app.helpers.config import EDGES_DIR, GRAPH_DIR, NODES_DIR, course_element_path, course_unit_path, judge_cache_path
from .io_utils import read_rows
from app.repositories.graph_files import read_course_groups

VIZ_PATH = GRAPH_DIR / "viz" / "graph.json"
OVERVIEW_CHARS = 200   # 과목 개요를 툴팁용으로 자르는 길이


def pick(path_fn):
    """전체 결과 파일이 있으면 그걸, 없고 시험(_test) 파일만 있으면 그걸 고른다. (경로, 시험 파일인지)를 돌려준다."""
    full = path_fn(False)
    if full.exists():
        return full, False
    test = path_fn(True)
    if test.exists():
        return test, True
    return full, False


TEST_NOTE = "⚠ 시험 결과 표시 중 — "


def nid(kind, key):
    """뷰어에서 쓰는 노드 id(종류 접두사를 붙여 종류 사이 키 충돌을 막음)."""
    return f"{kind}:{key}"


def read_jsonl_partial(path):
    """쓰는 중인 파일도 읽을 수 있게, 깨진 줄(마지막 줄이 쓰다 만 경우)은 건너뛰고 읽는다."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def load_nodes():
    """element를 뺀 노드를 뷰어 형식으로 읽고, element는 능력단위별 [키, 이름] 목록으로 모은다."""
    nodes = []
    # 교양 구분·외부 과정도 뷰어에서는 트랙 열에 그린다(category로 구분)
    for g in read_course_groups(NODES_DIR, EDGES_DIR)[0]:
        nodes.append({"id": nid("track", g["code"]), "t": "track", "label": g["name"], "category": g["category"]})
    if (NODES_DIR / "department.parquet").exists():
        for r in read_rows(NODES_DIR / "department.parquet"):
            nodes.append({"id": nid("department", r["dept_id"]), "t": "department", "label": r["name"],
                          "category": r["kind"]})
    for r in read_rows(NODES_DIR / "course.parquet"):
        ov = (r["overview"] or "").strip()
        nodes.append({"id": nid("course", r["course_code"]), "t": "course", "label": r["name"],
                      "code": r["course_code"], "credit": r["credit"],
                      "overview": ov[:OVERVIEW_CHARS] + ("…" if len(ov) > OVERVIEW_CHARS else "")})
    for r in read_rows(NODES_DIR / "job.parquet"):
        nodes.append({"id": nid("job", r["job_id"]), "t": "job", "label": r["name"], "code": r["job_id"]})
    for r in read_rows(NODES_DIR / "segment.parquet"):
        nodes.append({"id": nid("segment", r["segment_code"]), "t": "segment", "label": r["name"],
                      "code": r["segment_code"],
                      "path": " > ".join([r["large_name"], r["middle_name"], r["small_name"]])})
    for r in read_rows(NODES_DIR / "unit.parquet"):
        nodes.append({"id": nid("unit", r["unit_code"]), "t": "unit", "label": r["name"],
                      "code": r["unit_code"], "level": r["level"]})
    elements = defaultdict(list)
    for r in read_rows(NODES_DIR / "element.parquet"):
        elements[r["unit_code"]].append([r["element_key"], r["name"], r["element_no"]])
    for els in elements.values():
        els.sort(key=lambda e: e[2])
    return nodes, {u: [e[:2] for e in els] for u, els in elements.items()}


def load_inner_edges():
    """두 그래프 내부 엣지(course_track(교양·외부 포함), dept_track, job_segment, job_unit, segment_unit)를 뷰어 형식으로 읽는다."""
    edges = []
    for r in read_course_groups(NODES_DIR, EDGES_DIR)[1]:
        edges.append({"s": nid("course", r["src"]), "d": nid("track", r["dst"]), "type": "course_track",
                      "isu": r["isu_type"], "sem": r["semester"]})
    if (EDGES_DIR / "dept_track.parquet").exists():
        for r in read_rows(EDGES_DIR / "dept_track.parquet"):
            edges.append({"s": nid("department", r["src"]), "d": nid("track", r["dst"]), "type": "dept_track",
                          "note": r["note"]})
    for r in read_rows(EDGES_DIR / "job_segment.parquet"):
        edges.append({"s": nid("job", r["src"]), "d": nid("segment", r["dst"]), "type": "job_segment"})
    for r in read_rows(EDGES_DIR / "job_unit.parquet"):
        edges.append({"s": nid("job", r["src"]), "d": nid("unit", r["dst"]), "type": "job_unit",
                      "levels": r["title_levels"]})
    for r in read_rows(EDGES_DIR / "segment_unit.parquet"):
        edges.append({"s": nid("segment", r["src"]), "d": nid("unit", r["dst"]), "type": "segment_unit"})
    return edges


def load_judged():
    """judge 캐시에서 (과목, 요소)별 마지막 판단을 읽는다(쓰는 중이면 지금까지 끝난 것만)."""
    path, _ = pick(judge_cache_path)
    if not path.exists():
        return {}
    out = {}
    for r in read_jsonl_partial(path):
        if r.get("status") == "judged" and r.get("score") is not None:
            out[(r["course_code"], r["element_key"])] = r
    return out


def load_bridge_elements(judged):
    """과목→요소 통합 엣지를 만든다. judge 결과 파일이 없으면 캐시의 2점 이상을 임시로 쓴다. 탈락 후보도 붙인다."""
    path, is_test = pick(course_element_path)
    rows, source = [], ""
    if path.exists():
        source = (TEST_NOTE if is_test else "") + path.name
        for r in read_rows(path):
            rows.append({"course": r["course_code"], "el": r["element_key"], "score": r["score"],
                         "sim": r["best_sim"], "ev": r["evidence"], "rejected": False})
    else:
        jpath, j_test = pick(judge_cache_path)
        source = f"{TEST_NOTE if j_test else ''}{jpath.name} (임시: score ≥ {HIGH})"
        for (c, e), r in judged.items():
            if r["score"] >= HIGH:
                rows.append({"course": c, "el": e, "score": r["score"], "sim": r["best_sim"],
                             "ev": r["evidence"], "rejected": False})
    accepted = {(r["course"], r["el"]) for r in rows}
    for (c, e), r in judged.items():
        if (c, e) not in accepted and r["score"] < HIGH:
            rows.append({"course": c, "el": e, "score": r["score"], "sim": r["best_sim"],
                         "ev": r["evidence"], "rejected": True})
    return rows, source


def load_bridge_units(bridge_el, elements, elements_src=""):
    """과목→능력단위 통합 엣지를 읽는다. aggregate 결과가 없으면 aggregate.py와 같은 식으로 임시 계산한다."""
    path, is_test = pick(course_unit_path)
    if path.exists():
        return [{"s": nid("course", r["src"]), "d": nid("unit", r["dst"]), "type": "course_unit",
                 "weight": r["weight"], "coverage": r["coverage"], "max": r["max_score"],
                 "n_high": r["n_high"], "n_el": r["n_elements"]} for r in read_rows(path)], (TEST_NOTE if is_test else "") + path.name
    groups = defaultdict(list)
    for r in bridge_el:
        if not r["rejected"]:
            groups[(r["course"], r["el"].split("#")[0])].append(r["score"])
    out = []
    for (c, u), scores in sorted(groups.items()):
        total = len(elements.get(u, []))
        n_high = sum(1 for s in scores if s >= HIGH)
        if not total or not n_high:
            continue
        out.append({"s": nid("course", c), "d": nid("unit", u), "type": "course_unit",
                    "weight": round(n_high / total * max(scores) / 3, 4), "coverage": round(n_high / total, 4),
                    "max": max(scores), "n_high": n_high, "n_el": total})
    return out, "과목→요소에서 임시 계산" + (" (시험 결과 기반)" if TEST_NOTE in elements_src else "")


def main():
    nodes, elements = load_nodes()
    edges = load_inner_edges()
    judged = load_judged()
    bridge_el, el_source = load_bridge_elements(judged)
    bridge_unit, unit_source = load_bridge_units(bridge_el, elements, el_source)
    edges += bridge_unit

    ids = {n["id"] for n in nodes}
    broken = [e for e in edges if e["s"] not in ids or e["d"] not in ids]
    edges = [e for e in edges if e["s"] in ids and e["d"] in ids]

    meta = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "test_mode": TEST_NOTE in el_source or TEST_NOTE in unit_source,
        "bridge_element_source": el_source,
        "bridge_unit_source": unit_source,
        "judged_courses": len({c for c, _ in judged}),
        "node_counts": dict(Counter(n["t"] for n in nodes)) | {"element": sum(map(len, elements.values()))},
        "edge_counts": dict(Counter(e["type"] for e in edges))
                       | {"course_element": sum(not r["rejected"] for r in bridge_el),
                          "course_element_rejected": sum(r["rejected"] for r in bridge_el)},
        "dropped_broken_edges": len(broken),
    }
    VIZ_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(VIZ_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"meta": meta, "nodes": nodes, "elements": elements, "edges": edges, "bridge_el": bridge_el},
                  f, ensure_ascii=False, separators=(",", ":"))

    print(f"출력: {VIZ_PATH} ({VIZ_PATH.stat().st_size / 1e6:.1f} MB)")
    print("노드:", meta["node_counts"])
    print("엣지:", meta["edge_counts"])
    if meta["test_mode"]:
        print("※ 전체 결과 파일이 없어 시험(_test) 결과로 만들었습니다.")
    print(f"통합 엣지 출처: 과목→요소 = {el_source} / 과목→능력단위 = {unit_source}")
    if broken:
        print(f"끝 노드가 없어 뺀 엣지 {len(broken)}건")


if __name__ == "__main__":
    main()
