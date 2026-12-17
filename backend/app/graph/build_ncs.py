from collections import Counter, defaultdict

from app.helpers.config import NCS_CLPOS_CSV, NCS_JOB_TITLES_CSV, NCS_JOB_TITLES_MAP_CSV, NCS_KSA_CSV, NODE_SCHEMAS, REPORTS_DIR
from .io_utils import check_edge_endpoints, iter_csv, norm_unit_code, write_edges, write_nodes, write_rows

KSA_FIELD = {"수행준거": "performance_criteria", "지식": "knowledge", "기술": "skills", "태도": "attitude"}


def load_ksa():
    """KSA CSV를 읽어 세분류·능력단위·요소 노드 행과 세분류-단위 정보를 만든다."""
    segments, units, elements = {}, {}, {}
    for r in iter_csv(NCS_KSA_CSV):
        seg = r["세분류코드"].strip()
        segments.setdefault(seg, {
            "segment_code": seg, "name": r["세분류명"], "large_name": r["대분류"],
            "middle_name": r["중분류"], "small_name": r["소분류"],
        })
        unit = norm_unit_code(r["능력단위코드"])
        units.setdefault(unit, {
            "unit_code": unit, "name": r["능력단위명"], "level": int(r["수준"]),
            "full_code": r["능력단위코드"].strip(), "_seg": seg,
        })
        ekey = f"{unit}#{r['능력단위요소번호'].strip()}"
        e = elements.setdefault(ekey, {
            "element_key": ekey, "unit_code": unit, "element_no": int(r["능력단위요소번호"]),
            "name": r["능력단위요소명"], "_items": defaultdict(list),
        })
        e["_items"][r["구분"]].append((int(r["순번"]), r["내용"]))
    return segments, units, elements


def finish_elements(elements):
    """요소별로 구분(수행준거/지식/기술/태도) 내용을 순번대로 정렬해 리스트 속성으로 만든다."""
    rows = []
    for e in elements.values():
        row = {k: v for k, v in e.items() if k != "_items"}
        for ko, en in KSA_FIELD.items():
            row[en] = [t for _, t in sorted(e["_items"].get(ko, []))]
        rows.append(row)
    return rows


def load_titles(unit_codes):
    """직책-능력단위 CSV에서 (직책번호, 세분류코드)별 직책수준과 능력단위 집합을 모은다(KSA에 없는 단위는 건너뜀)."""
    titles = {}
    skipped = Counter()
    for r in iter_csv(NCS_CLPOS_CSV):
        unit = norm_unit_code(r["능력단위코드"])
        if unit not in unit_codes:
            skipped["단위코드 없음/KSA에 없음"] += 1
            continue
        key = (r["직책번호"].strip(), r["세분류코드"].strip())
        t = titles.setdefault(key, {"level": int(r["직책수준"]), "name": r["직책명"], "units": set()})
        t["units"].add(unit)
    return titles, skipped


def load_title_map(job_ids):
    """직책-직업 매핑 CSV에서 직업코드가 있는 행은 (직책번호, 세분류코드, 직업코드)로, 없는 행은 제외 목록으로 나눈다."""
    links, excluded, unknown_jobs = set(), [], set()
    for r in iter_csv(NCS_JOB_TITLES_MAP_CSV):
        tid, seg, job = r["직책번호"].strip(), r["세분류코드"].strip(), r["직업코드"].strip()
        if not job:
            excluded.append({"title_id": tid, "segment_code": seg, "title_name": r["원래직책명"], "reason": r["처리"]})
        elif job not in job_ids:
            unknown_jobs.add(job)
        else:
            links.add((job, tid, seg))
    return sorted(links), excluded, sorted(unknown_jobs)


def build():
    """NCS 노드(세분류·능력단위·요소·직업)와 엣지를 만들어 저장하고 개수를 출력한다."""
    segments, units, elements = load_ksa()
    titles, skipped = load_titles(set(units))
    jobs = [{"job_id": r["직업코드"].strip(), "name": r["직업명"].strip()} for r in iter_csv(NCS_JOB_TITLES_CSV)]
    links, excluded, unknown_jobs = load_title_map({j["job_id"] for j in jobs})

    seg_unit = [{"src": u["_seg"], "dst": u["unit_code"]} for u in units.values()]
    unit_rows = [{k: v for k, v in u.items() if k != "_seg"} for u in units.values()]
    elem_rows = finish_elements(elements)
    unit_elem = [{"src": e["unit_code"], "dst": e["element_key"], "element_no": e["element_no"]} for e in elem_rows]

    job_segs = defaultdict(set)
    per_unit = defaultdict(lambda: {"levels": set(), "ids": [], "names": []})
    no_units = []
    for job, tid, seg in links:
        if seg not in segments:
            no_units.append({"job_id": job, "title_id": tid, "segment_code": seg, "reason": "세분류 없음"})
            continue
        job_segs[job].add(seg)
        t = titles.get((tid, seg))
        if not t:
            no_units.append({"job_id": job, "title_id": tid, "segment_code": seg, "reason": "직책의 능력단위 없음"})
            continue
        for u in t["units"]:
            p = per_unit[(job, u)]
            p["levels"].add(t["level"])
            if tid not in p["ids"]:
                p["ids"].append(tid)
                p["names"].append(t["name"])

    job_seg = [{"src": j, "dst": s} for j, ss in sorted(job_segs.items()) for s in sorted(ss)]
    job_unit = [{"src": j, "dst": u, "title_levels": sorted(p["levels"]), "title_ids": p["ids"],
                 "title_names": p["names"]} for (j, u), p in per_unit.items()]

    counts = {
        "segment": write_nodes("segment", list(segments.values())),
        "unit": write_nodes("unit", unit_rows),
        "element": write_nodes("element", elem_rows),
        "job": write_nodes("job", jobs),
        "segment_unit": write_edges("segment_unit", seg_unit),
        "unit_element": write_edges("unit_element", unit_elem),
        "job_segment": write_edges("job_segment", job_seg),
        "job_unit": write_edges("job_unit", job_unit),
    }
    broken = {
        "segment_unit": check_edge_endpoints("segment_unit", "segment", "unit"),
        "unit_element": check_edge_endpoints("unit_element", "unit", "element"),
        "job_segment": check_edge_endpoints("job_segment", "job", "segment"),
        "job_unit": check_edge_endpoints("job_unit", "job", "unit"),
    }
    linked_jobs = {j for j, _, _ in links}
    unmatched_jobs = [j for j in jobs if j["job_id"] not in linked_jobs]
    write_rows(REPORTS_DIR / "unmatched_jobs.parquet", unmatched_jobs, NODE_SCHEMAS["job"]["types"])
    write_rows(REPORTS_DIR / "excluded_titles.parquet", excluded,
               dict(title_id="str", segment_code="str", title_name="str", reason="str"))
    write_rows(REPORTS_DIR / "title_without_units.parquet", no_units,
               dict(job_id="str", title_id="str", segment_code="str", reason="str"))

    print("개수:", counts)
    print("끊어진 엣지:", broken)
    print(f"직업-직책 연결 {len(links)}건, 직책 없는 직업 {len(unmatched_jobs)}, 제외된 직책 {len(excluded)}, "
          f"직업 파일에 없는 직업코드 {unknown_jobs}, 능력단위 없는 연결 {len(no_units)}")
    print("직책 CSV에서 건너뛴 행:", dict(skipped))


if __name__ == "__main__":
    build()
