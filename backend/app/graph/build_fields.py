"""상위 분야 목록(input/fields/field_top.csv)을 읽어 field 노드를 만든다. 비용 없음.

field_top.csv는 사람이 확정한 분야 목록이다. 열: field_id, 이름, 정의, (대표 과목, 과목 수, 관련 NCS 중분류), 내 수정.
`내 수정` 칸에 값을 적으면 그 값이 분야 이름이 된다(비어 있으면 `이름`). 이름을 합치거나 바꾸려면 이 파일만 고친다.
분야 id를 지우거나 추가해도 코드는 그대로이고, assign_fields의 캐시는 분야 목록이 바뀌면 자동으로 새로 판단한다.
"""
import sys

from app.helpers.config import FIELD_TOP_CSV
from .io_utils import iter_csv, write_nodes

SKIP_EXIT_CODE = 3   # 입력 파일이 없어 할 일이 없을 때(파이프라인이 실패로 보지 않음)


def read_field_rows(path=FIELD_TOP_CSV):
    """field_top.csv를 읽어 field 노드 행 목록을 만든다. 형식이 틀리면 ValueError."""
    rows, seen = [], set()
    for i, r in enumerate(iter_csv(path), 2):
        fid = (r.get("field_id") or "").strip()
        if not fid:
            continue
        name = (r.get("내 수정") or "").strip() or (r.get("이름") or "").strip()
        if not name:
            raise ValueError(f"{path.name} {i}행({fid}): 이름이 비어 있음")
        if fid in seen:
            raise ValueError(f"{path.name} {i}행: field_id 중복 {fid}")
        seen.add(fid)
        rows.append({"field_id": fid, "name": name, "level": "top", "parent_id": None,
                     "description": (r.get("정의") or "").strip(), "aliases": [], "source": "human"})
    if not rows:
        raise ValueError(f"{path.name}에 분야가 없음")
    return rows


def build():
    """field 노드를 저장하고 개수를 출력한다."""
    if not FIELD_TOP_CSV.exists():
        print(f"{FIELD_TOP_CSV} 가 없어 건너뜁니다. 분야 목록 CSV를 backend/input/fields/ 에 넣으면 만들어집니다.")
        sys.exit(SKIP_EXIT_CODE)
    rows = read_field_rows()
    n = write_nodes("field", rows)
    print(f"field {n}개: " + ", ".join(f"{r['field_id']} {r['name']}" for r in rows))


if __name__ == "__main__":
    build()
