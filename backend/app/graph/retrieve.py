import argparse
import random
from collections import Counter, defaultdict

import numpy as np

from app.helpers.config import CHUNKS_PATH, EDGES_DIR, NODES_DIR, candidates_path, embed_dir
from app.helpers.env import require_embed_model
from app.repositories.graph_files import read_course_groups
from .io_utils import check_rows, read_jsonl, read_rows, write_rows

TOP_K_PER_CHUNK = 30      # 과목 조각 하나당 뽑는 요소 조각 수
TOP_N_PER_COURSE = 40     # 과목마다 남기는 요소 수
COURSE_FILTER = None      # 시험용: 과목코드 리스트 또는 None(전체)
QUERY_BATCH = 500         # 한 번에 행렬곱할 과목 조각 수
TEST_COURSES = 30
TEST_QUOTA = {"전공/기타": 30}   # 시험 과목을 뽑을 때 구분별 개수
TEST_SEED = 42

CANDIDATE_SCHEMA = dict(
    key=["course_code", "element_key"],
    fields=["course_code", "element_key", "unit_code", "best_sim", "hits", "rank"],
    lists=["hits"],
    types=dict(course_code="str", element_key="str", unit_code="str", best_sim="float",
               hits="list[struct{chunk_id:str,kind:str,week:int,sim:float}]", rank="int"),
)


def load_vectors(model):
    """모델의 임베딩 폴더에서 chunk_id→L2 정규화된 벡터 행렬의 행 번호 대응을 읽어 온다."""
    emb_dir = embed_dir(model)
    ids = [r["chunk_id"] for r in read_jsonl(emb_dir / "ids.jsonl")]
    vecs = np.load(emb_dir / "vectors.npy").astype(np.float32)
    n = min(len(ids), len(vecs))
    vecs = vecs[:n]
    vecs /= np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-12)
    return {cid: i for i, cid in enumerate(ids[:n])}, vecs


def pick_test_courses(n=TEST_COURSES, seed=TEST_SEED, available=None):
    """전공/교양을 섞어 고정 시드로 시험용 과목코드를 무작위로 뽑는다."""
    groups, memberships = read_course_groups(NODES_DIR, EDGES_DIR)
    cats = {g["code"]: g["category"] for g in groups}
    course_cat = {}
    for e in memberships:
        course_cat.setdefault(e["src"], cats.get(e["dst"], ""))
    codes = sorted(c for c in course_cat if available is None or c in available)
    rng = random.Random(seed)
    picked = []
    for cat, quota in TEST_QUOTA.items():
        pool = [c for c in codes if course_cat[c] == cat]
        picked += rng.sample(pool, min(quota, len(pool)))
    rest = [c for c in codes if c not in set(picked)]
    picked += rng.sample(rest, min(max(n - len(picked), 0), len(rest)))
    return sorted(picked[:n])


def search(model, course_filter=None):
    """과목 조각별 상위 K 요소 조각을 찾아 과목 단위로 모으고 요소별 최고 유사도 순 상위 N개만 남긴다."""
    row_of, vecs = load_vectors(model)
    chunks = [c for c in read_rows(CHUNKS_PATH) if c["chunk_id"] in row_of]
    elems = [c for c in chunks if c["kind"] == "element"]
    queries = [c for c in chunks if c["kind"] != "element"
               and (course_filter is None or c["course_code"] in course_filter)]
    if not elems or not queries:
        raise SystemExit("임베딩된 요소 조각이나 과목 조각이 없습니다. embed.py를 먼저 돌려 주세요.")
    emat = vecs[[row_of[c["chunk_id"]] for c in elems]]
    k = min(TOP_K_PER_CHUNK, len(elems))

    found = defaultdict(dict)   # 과목코드 -> 요소 번호 -> {"best", "hits"}
    for start in range(0, len(queries), QUERY_BATCH):
        batch = queries[start:start + QUERY_BATCH]
        sims = vecs[[row_of[c["chunk_id"]] for c in batch]] @ emat.T
        top = np.argpartition(-sims, k - 1, axis=1)[:, :k]
        top_sims = np.take_along_axis(sims, top, axis=1)
        for q, idx_row, sim_row in zip(batch, top, top_sims):
            per_course = found[q["course_code"]]
            for ei, s in zip(idx_row, sim_row):
                slot = per_course.setdefault(int(ei), {"best": -1.0, "hits": []})
                slot["best"] = max(slot["best"], float(s))
                slot["hits"].append({"chunk_id": q["chunk_id"], "kind": q["kind"], "week": q["week"],
                                     "sim": round(float(s), 6)})
        print(f"검색 {min(start + QUERY_BATCH, len(queries))}/{len(queries)}", flush=True)

    rows = []
    for course, per_course in sorted(found.items()):
        best = sorted(per_course.items(), key=lambda kv: -kv[1]["best"])[:TOP_N_PER_COURSE]
        for rank, (ei, slot) in enumerate(best, 1):
            rows.append({
                "course_code": course, "element_key": elems[ei]["element_key"], "unit_code": elems[ei]["unit_code"],
                "best_sim": round(slot["best"], 6),
                "hits": sorted(slot["hits"], key=lambda h: -h["sim"]), "rank": rank,
            })
    return rows


def main():
    """명령행 인자로 과목 범위를 정해 후보를 만들고 저장한 뒤 과목 수·후보 수·평균을 출력한다."""
    model = require_embed_model()
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help=f"시험용 과목 {TEST_COURSES}개(--sample-size로 변경)만 처리")
    ap.add_argument("--sample-size", type=int, metavar="N",
                    help=f"--test로 고르는 과목 수(기본 {TEST_COURSES}, 시드와 선정 규칙은 그대로). 지정하면 시험 모드가 됨")
    ap.add_argument("--courses", nargs="+", help="처리할 과목코드 목록(--test, --sample-size보다 우선)")
    args = ap.parse_args()
    if args.sample_size is not None and args.sample_size < 1:
        ap.error("--sample-size는 1 이상이어야 합니다.")

    course_filter = COURSE_FILTER
    if args.courses:
        course_filter = args.courses
        if args.sample_size is not None:
            print("--courses를 지정했으므로 --sample-size는 무시합니다.")
    elif args.test or args.sample_size is not None:
        n = TEST_COURSES if args.sample_size is None else args.sample_size
        available = {c["course_code"] for c in read_rows(CHUNKS_PATH) if c["kind"] != "element"}
        course_filter = pick_test_courses(n=n, available=available)
    if course_filter is not None:
        course_filter = set(course_filter)
        print(f"과목 {len(course_filter)}개만 처리: {sorted(course_filter)}")

    rows = check_rows(search(model, course_filter), CANDIDATE_SCHEMA, "candidates")
    out = candidates_path(course_filter is not None)
    write_rows(out, rows, CANDIDATE_SCHEMA["types"])
    n_course = len(Counter(r["course_code"] for r in rows))
    print(f"과목 {n_course}개, 후보 {len(rows)}개, 과목당 평균 후보 {len(rows) / max(n_course, 1):.1f}개 → {out}")


if __name__ == "__main__":
    main()
