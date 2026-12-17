import csv
import json
import os
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from app.helpers.config import EDGES_DIR, EDGE_SCHEMAS, NODES_DIR, NODE_SCHEMAS, UNIT_CODE_LEN

ENCODINGS = ("utf-8-sig", "cp949")


def detect_encoding(path):
    """CSV 파일을 끝까지 읽어 보며 UTF-8(BOM 포함) 또는 CP949 중 맞는 인코딩을 찾는다."""
    for enc in ENCODINGS:
        try:
            with open(path, encoding=enc) as f:
                while f.read(1 << 20):
                    pass
            return enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"인코딩을 알 수 없음: {path}")


def iter_csv(path):
    """CSV를 인코딩 자동 판별로 한 줄씩 dict로 읽어 주는 제너레이터."""
    enc = detect_encoding(path)
    with open(path, encoding=enc, newline="") as f:
        yield from csv.DictReader(f)


def norm_unit_code(code):
    """능력단위코드의 버전 접미사를 떼고 앞 10자리만 돌려준다."""
    return (code or "").strip()[:UNIT_CODE_LEN]


SCALAR_TYPES = {"str": pa.string(), "int": pa.int64(), "float": pa.float64(), "bool": pa.bool_()}


def _split_top(text):
    """쉼표로 나누되 [] {} 안의 쉼표는 무시한다."""
    parts, depth, cur = [], 0, ""
    for ch in text:
        if ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return parts


def parse_type(spec):
    """'str', 'int', 'float', 'bool', 'list[타입]', 'struct{이름:타입,...}' 문자열을 pyarrow 타입으로 바꾼다."""
    spec = spec.strip()
    if spec in SCALAR_TYPES:
        return SCALAR_TYPES[spec]
    if spec.startswith("list[") and spec.endswith("]"):
        return pa.list_(parse_type(spec[5:-1]))
    if spec.startswith("struct{") and spec.endswith("}"):
        fields = []
        for part in _split_top(spec[7:-1]):
            name, _, sub = part.partition(":")
            fields.append((name.strip(), parse_type(sub)))
        return pa.struct(fields)
    raise ValueError(f"알 수 없는 타입: {spec}")


def make_schema(types):
    """{열 이름: 타입 문자열} → pyarrow 스키마(열 순서는 dict 순서)."""
    return pa.schema([(name, parse_type(spec)) for name, spec in types.items()])


def read_rows(path):
    """parquet 파일을 dict 목록으로 읽는다(리스트·구조체 값은 파이썬 리스트·dict로 복원된다)."""
    return pq.read_table(path).to_pylist()


def write_rows(path, rows, types):
    """행 목록을 types 스키마로 parquet(zstd)에 저장한다. 임시 파일에 쓴 뒤 바꿔치기해서 쓰다 만 파일이 남지 않는다."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pylist(list(rows), schema=make_schema(types))
    tmp = path.with_name(path.name + ".tmp")
    pq.write_table(table, tmp, compression="zstd")
    os.replace(tmp, path)


def read_jsonl(path):
    """JSON Lines 파일을 한 줄씩 dict로 읽는 제너레이터(판단 캐시와 임베딩 ids용)."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def check_rows(rows, schema, label):
    """필수 키 존재, 리스트 속성 타입, 키 중복을 검사하고 속성 순서를 맞춘 행 목록을 돌려준다."""
    fields, lists, key = schema["fields"], set(schema["lists"]), schema["key"]
    seen, out = set(), []
    for i, row in enumerate(rows, 1):
        if set(row) != set(fields):
            raise ValueError(f"{label} {i}번째 행 속성 불일치: 부족={set(fields) - set(row)} 초과={set(row) - set(fields)}")
        for f in lists:
            if not isinstance(row[f], list):
                raise ValueError(f"{label} {i}번째 행 {f}는 리스트여야 함")
        k = tuple(row[x] for x in key)
        if k in seen:
            raise ValueError(f"{label} 키 중복: {k}")
        seen.add(k)
        out.append({f: row[f] for f in fields})
    return out


def write_jsonl(path, rows):
    """행 목록을 UTF-8 JSON Lines(한글 그대로)로 저장한다."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_nodes(name, rows):
    """노드 종류 이름으로 스키마를 찾아 검사 후 nodes 폴더에 저장하고 개수를 돌려준다."""
    schema = NODE_SCHEMAS[name]
    rows = check_rows(rows, schema, f"node:{name}")
    write_rows(NODES_DIR / schema["file"], rows, schema["types"])
    return len(rows)


def write_edges(name, rows):
    """엣지 종류 이름으로 스키마를 찾아 검사 후 edges 폴더에 저장하고 개수를 돌려준다."""
    schema = EDGE_SCHEMAS[name]
    rows = check_rows(rows, schema, f"edge:{name}")
    write_rows(EDGES_DIR / schema["file"], rows, schema["types"])
    return len(rows)


def check_edge_endpoints(edge_name, src_node, dst_node):
    """엣지의 src/dst가 실제 노드 파일에 있는지 검사해 없는 개수를 돌려준다."""
    es, ns, nd = EDGE_SCHEMAS[edge_name], NODE_SCHEMAS[src_node], NODE_SCHEMAS[dst_node]
    src_keys = {r[ns["key"][0]] for r in read_rows(NODES_DIR / ns["file"])}
    dst_keys = {r[nd["key"][0]] for r in read_rows(NODES_DIR / nd["file"])}
    return sum(1 for r in read_rows(EDGES_DIR / es["file"]) if r["src"] not in src_keys or r["dst"] not in dst_keys)
