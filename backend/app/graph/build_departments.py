from app.helpers.config import DEPTS_TRACKS_CSV, NODES_DIR
from .io_utils import check_edge_endpoints, iter_csv, read_rows, write_edges, write_nodes

CATEGORY_ROW = "구분"       # kind가 이 값이면 교양·외부 분류 행(학부·트랙 아님)
UNASSIGNED = "미분류"       # group이 이 값이면 소속 학부를 모르는 트랙(학부에 연결하지 않음)


def group_kind(name):
    """group 이름으로 학부 종류를 정한다. '…학부'는 학부, '…대학'은 학부묶음."""
    if name.endswith("학부"):
        return "학부"
    if name.endswith("대학"):
        return "학부묶음"
    raise ValueError(f"{DEPTS_TRACKS_CSV.name}: group 이름은 '학부'나 '대학'으로 끝나야 함(또는 {UNASSIGNED}): {name}")


def classify(rows, tracks):
    """표의 행과 트랙 {코드: 이름}으로 (학부 노드, 학부→트랙 엣지, 경고 목록)을 만든다. 저장은 하지 않는다."""
    departments, edges, warnings, seen = {}, [], [], set()
    for i, r in enumerate(rows, 2):
        row = {k: (v or "").strip() for k, v in r.items() if k}
        if row["kind"] == CATEGORY_ROW:
            continue
        code, group = row["track_code"], row["group"]
        if code not in tracks:
            raise ValueError(f"{DEPTS_TRACKS_CSV.name} {i}행: courses.json의 전공 트랙에 없는 track_code {code} ({row['name']})")
        if code in seen:
            raise ValueError(f"{DEPTS_TRACKS_CSV.name} {i}행: track_code 중복 {code}")
        seen.add(code)
        if row["name"] != tracks[code]:
            warnings.append(f"이름 다름 {code}: 표 '{row['name']}' / courses.json '{tracks[code]}'")
        if group == UNASSIGNED:
            continue
        departments.setdefault(group, {"dept_id": group, "name": group, "kind": group_kind(group)})
        edges.append({"src": group, "dst": code, "note": row.get("note", "")})
    warnings += [f"표에 없는 트랙 {code} {tracks[code]}" for code in sorted(set(tracks) - seen)]
    return list(departments.values()), edges, warnings


def build():
    """학부-트랙 매핑표에서 학부 노드와 학부→트랙 엣지를 만들어 저장한다(build_courses를 먼저 실행해야 함)."""
    tracks = {r["track_code"]: r["name"] for r in read_rows(NODES_DIR / "track.parquet")}
    departments, edges, warnings = classify(iter_csv(DEPTS_TRACKS_CSV), tracks)
    for w in warnings:
        print(f"[경고] {w}")

    n_dept = write_nodes("department", departments)
    n_edge = write_edges("dept_track", edges)
    bad = check_edge_endpoints("dept_track", "department", "track")
    print(f"department {n_dept}, dept_track {n_edge}, 끊어진 엣지 {bad}")


if __name__ == "__main__":
    build()
