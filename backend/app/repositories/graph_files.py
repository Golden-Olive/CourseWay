"""그래프 결과 파일 읽기 (parquet 우선, 없으면 jsonl)

팀원 그래프 코드가 결과를 .parquet로 저장함 (예전 결과는 .jsonl)
- 파일 이름에서 확장자를 뺀 경로를 받음 (예: output/nodes/course → course.parquet 또는 course.jsonl)
- export 파일의 properties는 parquet에서 JSON 글자로 저장돼 있어서 dict로 바꿔 줌
"""
import json
from pathlib import Path


def table_path(stem: Path) -> Path | None:
    """있는 파일 경로 (parquet → jsonl 순서, 둘 다 없으면 None)"""
    for suffix in (".parquet", ".jsonl"):
        path = Path(f"{stem}{suffix}")
        if path.exists():
            return path
    return None


# 과목이 속하는 묶음: (노드 파일, 코드 열, 과목→묶음 엣지 파일, category)
# 전공 트랙은 노드에 적힌 category를 쓰고, 교양·외부는 파일 종류가 곧 category
COURSE_GROUPS = (
    ("track", "track_code", "course_track", None),
    ("liberal_area", "area_code", "course_liberal", "교양"),
    ("external_program", "program_code", "course_external", "외부/학점인정"),
)


def read_course_groups(nodes_dir: Path, edges_dir: Path) -> tuple[list[dict], list[dict]]:
    """(묶음 [{code, name, category}], 과목→묶음 엣지 [{src, dst, isu_type, semester}])

    트랙·교양·외부를 한 번에 읽는다. 교양·외부 파일이 없으면 건너뜀 (나누기 전 결과는 track에 다 들어 있음)
    """
    groups, edges = [], []
    for node, code_key, edge, category in COURSE_GROUPS:
        node_stem, edge_stem = Path(nodes_dir) / node, Path(edges_dir) / edge
        if category and (table_path(node_stem) is None or table_path(edge_stem) is None):
            continue
        groups += [
            {"code": r.get(code_key), "name": r.get("name"), "category": category or r.get("category") or ""}
            for r in read_rows(node_stem)
        ]
        edges += read_rows(edge_stem)
    return groups, edges


def read_rows(stem: Path) -> list[dict]:
    path = table_path(stem)
    if path is None:
        raise FileNotFoundError(f"그래프 파일이 없습니다: {stem}.parquet (또는 .jsonl)")
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq   # parquet을 읽을 때만 필요
        rows = pq.read_table(path).to_pylist()
    else:
        with open(path, encoding="utf-8-sig") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    for r in rows:
        if isinstance(r.get("properties"), str):
            r["properties"] = json.loads(r["properties"] or "{}")
    return rows
