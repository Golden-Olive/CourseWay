import argparse
import json
from collections import Counter
from datetime import datetime

from app.helpers.config import EDGES_DIR, EDGE_SCHEMAS, GRAPH_DIR, NODES_DIR, NODE_SCHEMAS, course_element_path, course_unit_path, judge_cache_path
from .io_utils import read_jsonl, write_jsonl

EXPORT_DIR = GRAPH_DIR / "export"
NODE_TYPES = ["course", "track", "job", "segment", "unit", "element"]
# 엣지 종류별 (시작 노드 종류, 끝 노드 종류)
EDGE_ENDS = {
    "course_track": ("course", "track"),
    "job_segment": ("job", "segment"),
    "job_unit": ("job", "unit"),
    "segment_unit": ("segment", "unit"),
    "unit_element": ("unit", "element"),
    "course_element": ("course", "element"),
    "course_unit": ("course", "unit"),
}
COURSE_ELEMENT_PROPS = ["score", "evidence", "best_sim", "hit_weeks", "judge_model", "prompt_version", "score1", "verify_version"]
NOT_YET = {"nodes": ["topic"], "edges": ["course_job", "course_course", "course_topic"]}


def node_path(t):
    """노드 종류의 입력 파일 경로를 돌려준다."""
    return NODES_DIR / NODE_SCHEMAS[t]["file"]


def edge_path(name, test):
    """엣지 종류의 입력 파일 경로를 돌려준다(course_element는 --test면 _test 파일)."""
    if name == "course_element":
        return course_element_path(test)
    if name == "course_unit":
        return course_unit_path(test)
    return EDGES_DIR / EDGE_SCHEMAS[name]["file"]


def load_edges(name, test):
    """엣지 파일을 {type, source, target, properties} 형태로 바꿔 읽는다(파일이 없으면 None)."""
    path = edge_path(name, test)
    if not path.exists():
        return None
    if name == "course_element":
        keys = lambda r: (r["course_code"], r["element_key"], {k: r.get(k) for k in COURSE_ELEMENT_PROPS})
    else:
        extra = [f for f in EDGE_SCHEMAS[name]["fields"] if f not in ("src", "dst")]
        keys = lambda r: (r["src"], r["dst"], {k: r[k] for k in extra})
    out = []
    for r in read_jsonl(path):
        s, d, props = keys(r)
        out.append({"type": name, "source_type": EDGE_ENDS[name][0], "source": s,
                    "target_type": EDGE_ENDS[name][1], "target": d, "properties": props})
    return out


def pick_test_courses(ce_edges):
    """판단이 끝난 시험 과목 코드 집합을 캐시에서 읽고, 캐시가 없으면 course_element_test에 나온 과목으로 대신한다."""
    cache = judge_cache_path(True)
    if cache.exists():
        found = {r["course_code"] for r in read_jsonl(cache) if r["status"] == "judged"}
        if found:
            return found
    return {e["source"] for e in ce_edges}


def subset_for_test(edges):
    """시험 과목에서 출발해 닿는 요소·능력단위·세분류·직업·트랙과 그 사이 엣지만 남긴 일관된 하위 그래프를 만든다."""
    ce = edges["course_element"] or []
    courses = pick_test_courses(ce)
    ce = [e for e in ce if e["source"] in courses]
    elems = {e["target"] for e in ce}
    units = {k.split("#")[0] for k in elems}
    keep = {"course": courses, "element": elems, "unit": units}
    keep["track"] = {e["target"] for e in edges["course_track"] if e["source"] in courses}
    keep["segment"] = {e["source"] for e in edges["segment_unit"] if e["target"] in units}
    keep["job"] = {e["source"] for e in edges["job_unit"] if e["target"] in units}
    sub = {"course_element": ce}
    for name, (st, tt) in EDGE_ENDS.items():
        if name != "course_element":
            sub[name] = [e for e in edges[name] if e["source"] in keep[st] and e["target"] in keep[tt]]
    return keep, sub


def collect(test):
    """입력 파일을 읽어 (노드 목록, 엣지 목록, 없는 엣지 파일, 사용한 입력 경로)를 만든다."""
    edges, missing, used = {}, [], []
    for name in EDGE_ENDS:
        edges[name] = load_edges(name, test)
        if edges[name] is None:
            missing.append(name)
            edges[name] = []
        else:
            used.append(edge_path(name, test))
    keep = None
    if test:
        keep, edges = subset_for_test(edges)
    nodes = []
    for t in NODE_TYPES:
        key = NODE_SCHEMAS[t]["key"][0]
        used.append(node_path(t))
        for r in read_jsonl(node_path(t)):
            if keep is None or r[key] in keep[t]:
                nodes.append({"type": t, "key": r[key], "properties": r})
    return nodes, [e for name in EDGE_ENDS for e in edges[name]], missing, used


def check_consistency(nodes, edges):
    """노드 키 중복과 끝 노드가 없는 엣지를 세어 문제가 있으면 중단한다."""
    ids = [(n["type"], n["key"]) for n in nodes]
    id_set = set(ids)
    broken = [e for e in edges if (e["source_type"], e["source"]) not in id_set
              or (e["target_type"], e["target"]) not in id_set]
    if len(ids) != len(id_set) or broken:
        raise SystemExit(f"일관성 오류: 노드 중복 {len(ids) - len(id_set)}, 끊어진 엣지 {len(broken)}")


def main():
    """--test 여부에 따라 하위 그래프나 전체 그래프를 nodes.jsonl, edges.jsonl, manifest.json으로 저장한다."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="시험 과목 하위 그래프를 export/sample/에 저장")
    test = ap.parse_args().test

    nodes, edges, missing, used = collect(test)
    check_consistency(nodes, edges)
    out_dir = EXPORT_DIR / "sample" if test else EXPORT_DIR
    write_jsonl(out_dir / "nodes.jsonl", nodes)
    write_jsonl(out_dir / "edges.jsonl", edges)

    node_counts = dict(Counter(n["type"] for n in nodes))
    edge_counts = dict(Counter(e["type"] for e in edges))
    ce = [e["properties"] for e in edges if e["type"] == "course_element"]
    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "mode": "test" if test else "full",
        "node_counts": node_counts, "edge_counts": edge_counts,
        "judge_model": sorted({p["judge_model"] for p in ce}),
        "prompt_version": sorted({p["prompt_version"] for p in ce}),
        "input_files": [str(p.relative_to(GRAPH_DIR.parent)).replace("\\", "/") for p in used],
        "missing_input_edges": missing,
        "not_yet_created": NOT_YET,
    }
    with open(out_dir / "manifest.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"모드 {manifest['mode']} → {out_dir}")
    print("노드:", node_counts, "합계", len(nodes))
    print("엣지:", edge_counts, "합계", len(edges))
    print("끊어진 엣지 0, 노드 키 중복 0")
    print("아직 없음:", NOT_YET, "| 입력 파일이 없어 빠진 엣지:", missing or "없음")


if __name__ == "__main__":
    main()
