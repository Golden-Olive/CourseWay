"""과목→요소 점수(course_element)를 능력단위 단위로 올려 과목→능력단위 엣지(course_unit)를 만든다.

API 호출 없이 로컬 계산만 한다.
요소 키(예: 0803020702#3)에서 '#' 앞부분이 능력단위 코드다.

한 엣지(과목×능력단위)의 값:
  coverage   = (점수 2 이상 요소 수) / (그 능력단위의 전체 요소 수)
  max_score  = 점수 있는 요소 중 최댓값
  weight     = round(coverage * max_score / 3, 4)  (0~1, 직업 단위 합산 등에 쓰는 가중치)
  mean_score = 점수 있는 요소의 평균
  n_high / n_scored / n_elements = 2점 이상 요소 수 / 점수 있는 요소 수 / 전체 요소 수
  top_elements = 점수 높은 요소 상위 TOP_N개(요소 키, 이름, 점수, 근거)
2점 이상 요소가 하나도 없는 능력단위는 엣지를 만들지 않는다.

실행(backend/ 에서):
  python -m app.graph.aggregate --test   # course_element_test.parquet → course_unit_test.parquet
  python -m app.graph.aggregate          # course_element.parquet → course_unit.parquet
"""
import argparse
import sys
from collections import Counter, defaultdict

from app.helpers.config import EDGES_DIR, NODES_DIR, course_element_path, course_unit_path
from app.helpers.config import EDGE_SCHEMAS
from .io_utils import check_rows, read_rows, write_rows

HIGH = 2      # 이 점수 이상이면 '커버한 요소'
TOP_N = 3     # 근거로 담을 요소 수


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="course_element_test.parquet을 읽어 course_unit_test.parquet로 저장")
    args = ap.parse_args()

    src = course_element_path(args.test)
    if not src.exists():
        sys.exit(f"입력 파일이 없습니다: {src}")

    # 능력단위별 전체 요소 수(unit_element 엣지)
    n_elements = Counter(r["src"] for r in read_rows(EDGES_DIR / "unit_element.parquet"))
    # 요소 이름(근거 표시용)
    names = {r["element_key"]: r["name"] for r in read_rows(NODES_DIR / "element.parquet")}

    # (과목, 능력단위) → 요소 점수 행들 (같은 요소가 중복되면 점수 높은 쪽만)
    groups = defaultdict(dict)
    for r in read_rows(src):
        unit = r["element_key"].split("#")[0]
        cur = groups[(r["course_code"], unit)].get(r["element_key"])
        if cur is None or r["score"] > cur["score"]:
            groups[(r["course_code"], unit)][r["element_key"]] = r

    rows, courses, skipped_unknown = [], set(), 0
    for (course, unit), els in sorted(groups.items()):
        total = n_elements.get(unit, 0)
        if total == 0:
            skipped_unknown += 1
            continue
        scores = [e["score"] for e in els.values()]
        n_high = sum(1 for s in scores if s >= HIGH)
        if n_high == 0:
            continue
        top = sorted(els.values(), key=lambda e: (-e["score"], e["element_key"]))[:TOP_N]
        rows.append({
            "src": course, "dst": unit,
            "coverage": round(n_high / total, 4),
            "max_score": max(scores),
            "weight": round(n_high / total * max(scores) / 3, 4),
            "mean_score": round(sum(scores) / len(scores), 3),
            "n_high": n_high, "n_scored": len(scores), "n_elements": total,
            "top_elements": [{"element_key": e["element_key"], "name": names.get(e["element_key"], ""),
                              "score": e["score"], "evidence": e["evidence"]} for e in top],
        })
        courses.add(course)

    out = course_unit_path(args.test)
    # 스키마 검사(속성·순서·키 중복) 후 저장. write_edges는 시험 모드 경로를 못 쓰므로 check_rows + write_rows로 한다.
    rows = check_rows(rows, EDGE_SCHEMAS["course_unit"], "edge:course_unit")
    write_rows(out, rows, EDGE_SCHEMAS["course_unit"]["types"])

    print(f"입력: {src}")
    print(f"출력: {out}")
    print(f"과목 수: {len(courses)} / 엣지 수: {len(rows)}" + (f" / 전체 요소 수를 모르는 능력단위 제외: {skipped_unknown}" if skipped_unknown else ""))
    bins = Counter()
    for r in rows:
        bins[min(int(r["coverage"] * 5), 4)] += 1
    print("coverage 분포:")
    for i in range(5):
        hi = "]" if i == 4 else ")"
        print(f"  {i * 0.2:.1f} ~ {(i + 1) * 0.2:.1f}{hi}: {bins[i]}")
    ws = [r["weight"] for r in rows]
    if ws:
        print(f"weight 최소 {min(ws)} / 최대 {max(ws)} / 평균 {sum(ws) / len(ws):.4f}")
    print("max_score 분포:", dict(sorted(Counter(r["max_score"] for r in rows).items())))


if __name__ == "__main__":
    main()
