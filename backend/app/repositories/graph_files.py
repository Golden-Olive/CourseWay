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
