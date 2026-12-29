"""DB의 빈 연결 채우기 (사전 데이터 파이프라인 fill 단계): 직무가 없는 직업 → 직무, 과목이 없는 직무 → 과목

채우는 방법은 사전 데이터 파이프라인(warm)과 같은 함수를 그대로 씀

backend 폴더에서 실행:
    python -m app.batch.fill_gaps all --save         # 1 + 2를 한 번에 (파이프라인)
    python -m app.batch.duty_profile                 # 0. 직무 설명 만들기 (처음 한 번)
    python -m app.batch.fill_gaps jobs                   # 1. 직무가 0개인 직업 → 직무 (미리보기)
    python -m app.batch.fill_gaps jobs --save
    python -m app.batch.fill_gaps courses --limit 3      # 2. 과목이 0개인 직무 → 과목 (미리보기)
    python -m app.batch.fill_gaps courses --save
    python -m app.batch.fill_gaps roadmap                # 3. 직업별 로드맵이 나오는지 확인 (AI 없음, 저장 안 함)

결과 파일 (output/duty_extra, 엑셀로 열기)
    filled.csv  : 이 스크립트가 채운 직무-과목
    empty.csv   : 그래도 과목이 0개인 직무
    roadmap.csv : 직업별 로드맵 확인 결과
"""
import argparse
import csv
import json
import logging

from app.batch.combo_roadmap import ComboRoadmapBuilder
from app.batch.config import BATCH_CONFIG
from app.batch.duty_profile import PROFILE_PATH
from app.batch.duty_supplement import COURSES_PATH, MATCHES_PATH, RULE_VERSION, CourseSupplementer
from app.batch.track_combos import TrackComboFinder
from app.crag.config import CRAGConfig
from app.crag.llm import OpenAILLM
from app.domain.models import Duty, DutyCourseLink, Job
from app.helpers.failure_log import record_failure
from app.repositories.graph_repository import get_graph
from app.repositories.roadmap_repository import create_roadmap_repository
from app.repositories.track_catalog import load_track_catalog
from app.roadmap.factory import build_duty_finder, build_duty_linker

OUT_DIR = MATCHES_PATH.parent
EMPTY_JOBS = (
    "SELECT j.code, j.name FROM jobs j LEFT JOIN job_duties jd ON jd.job_id = j.id "
    "WHERE jd.job_id IS NULL ORDER BY j.code"
)
EMPTY_DUTIES = (
    "SELECT DISTINCT d.code, d.name FROM job_duties jd JOIN ncs_duties d ON d.id = jd.duty_id "
    "LEFT JOIN duty_courses dc ON dc.duty_id = d.id WHERE dc.duty_id IS NULL ORDER BY d.code"
)
JOB_DUTIES = (
    "SELECT j.name AS job, d.code FROM job_duties jd "
    "JOIN jobs j ON j.id = jd.job_id JOIN ncs_duties d ON d.id = jd.duty_id"
)
GRAPH_METHOD, PROFILE_METHOD, NONE_METHOD = "그래프(CRAG)", "직무 설명", "없음"


# ----------------------------------------------------------------------
# 1. 직업 → 직무
# ----------------------------------------------------------------------
def fill_jobs(repo, finder, save: bool) -> None:
    jobs = [Job(id=r.code, name=r.name) for r in repo._all(EMPTY_JOBS)]
    print(f"직무가 0개인 직업: {len(jobs)}개")
    missing = []
    for job in jobs:
        duties = finder.find_duties(job)
        if not duties:
            missing.append(job.name)
            continue
        print(f"  {job.name} → {', '.join(d.name for d in duties)}")
        if save:
            repo.save_job_duties(job.id, duties)
    print(f"직무 찾음 {len(jobs) - len(missing)} / 못 찾음 {len(missing)} {missing if missing else ''}")


# ----------------------------------------------------------------------
# 2. 직무 → 과목
# ----------------------------------------------------------------------
def judge(code: str, name: str, graph, linker, supplementer) -> dict:
    """직무 1개 판정. 그래프 후보가 없으면 근거 수집(웹 검색)이 쓸데없어서 바로 보충 (결과는 같음)"""
    if graph.course_codes_of_duty(code):
        links = linker.link_with_evidence(Duty(id=code, name=name))[0]
    else:
        links = supplementer.links(code, name)
    method, notes = NONE_METHOD, {}
    if links:
        method = PROFILE_METHOD if links[0].source == "extra" else GRAPH_METHOD
        if method == PROFILE_METHOD:
            notes = {p["code"]: p["quote"] for p in supplementer._saved(code) or []}
    return {"rule": RULE_VERSION, "code": code, "name": name, "method": method,
            "links": [{"course": l.course_id, "weight": l.weight,
                       "note": notes.get(l.course_id) or l.ncs_unit or ""} for l in links]}


def fill_courses(repo, graph, linker, supplementer, save: bool, limit=None, out_dir=OUT_DIR) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_path = out_dir / "filled.jsonl"       # 판정한 직무는 --save 때 다시 호출하지 않음
    results = {}
    if cache_path.exists():
        rows = [json.loads(x) for x in cache_path.read_text(encoding="utf-8").splitlines() if x.strip()]
        results = {r["code"]: r for r in rows if r.get("rule") == RULE_VERSION}

    targets = [(r.code, r.name) for r in repo._all(EMPTY_DUTIES)]
    duties = targets[:limit]
    print(f"과목이 0개인 직무 {len(targets)}개 중 {len(duties)}개 처리")
    counts = {GRAPH_METHOD: 0, PROFILE_METHOD: 0, NONE_METHOD: 0, "failed": 0}
    for i, (code, name) in enumerate(duties, 1):
        print(f"({i}/{len(duties)}) {name}")
        try:
            result = results.get(code)
            if result is None:
                result = judge(code, name, graph, linker, supplementer)
                with open(cache_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(result, ensure_ascii=False) + "\n")
                results[code] = result
            if result["links"] and save:
                repo.save_duty_links(code, [DutyCourseLink(duty_id=code, course_id=l["course"], weight=l["weight"])
                                            for l in result["links"]])
        except Exception as e:
            print(f"    실패: {e}")
            record_failure("fill_gaps", f"직무 {name}", e)
            counts["failed"] += 1
            continue
        counts[result["method"]] += 1

    jobs_of: dict[str, set[str]] = {}
    for r in repo._all(JOB_DUTIES):
        jobs_of.setdefault(r.code, set()).add(r.job)
    write_reports(results, jobs_of, out_dir)
    return counts


def write_reports(results: dict, jobs_of: dict, out_dir) -> None:
    names = {}
    if COURSES_PATH.exists():
        names = {c["kwamokcode"]: c["kwamokname"] for c in json.loads(COURSES_PATH.read_text(encoding="utf-8"))}
    with open(out_dir / "filled.csv", "w", encoding="utf-8-sig", newline="") as f, \
         open(out_dir / "empty.csv", "w", encoding="utf-8-sig", newline="") as g:
        filled, empty = csv.writer(f), csv.writer(g)
        filled.writerow(["직업", "직무코드", "직무", "과목코드", "과목", "채운 방법", "기여도", "근거"])
        empty.writerow(["직업", "직무코드", "직무"])
        for code, r in sorted(results.items()):
            jobs = ", ".join(sorted(jobs_of.get(code, [])))
            if not r["links"]:
                empty.writerow([jobs, code, r["name"]])
            for l in r["links"]:
                filled.writerow([jobs, code, r["name"], l["course"], names.get(l["course"], l["course"]),
                                 r["method"], l["weight"], l["note"]])


# ----------------------------------------------------------------------
# 3. 로드맵 확인: 직업마다 1위 트랙 세트로 1~6단계만 만들어 봄 (7단계 빈 학기 채우기 제외, 저장 안 함)
# ----------------------------------------------------------------------
def check_job(repo, job, combo_finder, builder) -> list:
    """→ [직업, 직무 수, 직업 과목 수, 트랙 조합 수, 1위 세트, 로드맵에 들어간 직업 과목 수, 총 학점, 상태]"""
    duties = repo.list_job_duties(job.id)
    courses = {c.course_id: c.weight for c in repo.list_roadmap_courses(job.id)}
    row = [job.name, len(duties), len(courses), 0, "", 0, 0]
    if not duties:
        return row + ["직무 없음"]
    if not courses:
        return row + ["과목 없음"]
    names = {d.id: d.name for d in duties}
    course_duties: dict[str, list[str]] = {}
    for link in repo.list_links(duty_ids=list(names)):
        found = course_duties.setdefault(link.course_id, [])
        if link.duty_id in names and names[link.duty_id] not in found:
            found.append(names[link.duty_id])
    combos = combo_finder.find(courses, course_duties, list(names))
    if not combos:
        return row + ["트랙 조합 없음"]
    roadmap = builder._build(job, "check", combo_finder.tracks_of(combos[0]))
    included = sum(code in roadmap.placements for code in courses)
    row[3:] = [len(combos), " + ".join(roadmap.track_names), included, sum(s["credits"] for s in roadmap.semesters)]
    return row + ["생성" if included == len(courses) else "생성 (직업 과목 일부 빠짐)"]


def check_roadmaps(repo, graph, catalog, out_dir=OUT_DIR) -> None:
    combo_finder = TrackComboFinder(catalog, graph)
    builder = ComboRoadmapBuilder(repo, catalog, store=None)      # filler 없음 = AI 호출 없음
    rows, counts = [], {}
    for job in repo.list_jobs():
        try:
            row = check_job(repo, job, combo_finder, builder)
        except Exception as e:
            row = [job.name, "", "", "", "", "", "", f"오류: {e}"]
        rows.append(row)
        counts[row[-1]] = counts.get(row[-1], 0) + 1
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "roadmap.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["직업", "직무 수", "직업 과목 수", "트랙 조합 수", "1위 세트", "들어간 직업 과목", "총 학점", "상태"])
        w.writerows(rows)
    for state, n in counts.items():
        print(f"  {state}: {n}개")
    print(f"확인: {out_dir / 'roadmap.csv'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="빈 연결 채우기 + 로드맵 확인")
    parser.add_argument("step", choices=["jobs", "courses", "all", "roadmap"])
    parser.add_argument("--save", action="store_true", help="DB에 저장 (jobs, courses, all)")
    parser.add_argument("--limit", type=int, help="courses: 직무를 앞에서 N개만")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING if args.step == "roadmap" else logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    repo, graph = create_roadmap_repository(), get_graph()
    if args.step == "roadmap":
        check_roadmaps(repo, graph, load_track_catalog())
        return
    llm = OpenAILLM(model=CRAGConfig().llm_model)
    if args.step in ("jobs", "all"):
        fill_jobs(repo, build_duty_finder(BATCH_CONFIG.duty_finder, graph, llm), args.save)
    if args.step in ("courses", "all"):
        if not PROFILE_PATH.exists():
            raise SystemExit("직무 설명이 없습니다. 먼저 python -m app.batch.duty_profile 를 실행하세요")
        linker = build_duty_linker(BATCH_CONFIG.duty_linker, graph, llm)
        c = fill_courses(repo, graph, linker, CourseSupplementer(llm), args.save, args.limit)
        print(f"\n그래프 방식 {c[GRAPH_METHOD]} / 직무 설명 보충 {c[PROFILE_METHOD]} / "
              f"여전히 0개 {c[NONE_METHOD]} / 실패 {c['failed']}")
        print(f"확인: {OUT_DIR / 'filled.csv'}, {OUT_DIR / 'empty.csv'}")
    print("저장 완료" if args.save else "미리보기라서 DB에는 저장하지 않았습니다. 저장하려면 --save를 붙이세요.")


if __name__ == "__main__":
    main()
