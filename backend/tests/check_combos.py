"""(직업, 트랙 2개 / 학과 1개) 로드맵이 비는 경우 찾기. 조회만 함 (AI 호출·DB 저장 없음)

    python -m tests.check_combos

1. 직업 선택 쪽: 직업마다 추천 트랙 세트 전부를 1~6단계로 만들어 봄
2. 트랙 선택 쪽: 고를 수 있는 세트 전부를 직업 과목 없이 만들어 봄 (가장 나쁜 경우)
3. 트랙 선택 화면: 세트마다 추천 직업 수 (직업 선택 쪽과 같은 조합 기준)
결과: output/duty_extra/combo_check.csv (문제 있는 것만)
"""
import csv
import logging
from functools import cache
from itertools import combinations
from types import SimpleNamespace

from app.batch.combo_roadmap import ComboRoadmapBuilder
from app.batch.duty_supplement import MATCHES_PATH
from app.batch.track_jobs import ComboJobFinder
from app.batch.track_combos import COMBO_SIZE, TrackComboFinder
from app.domain.track_combo import roadmap_hash
from app.roadmap.factory import default_combo_store
from app.repositories.graph_repository import get_graph
from app.repositories.roadmap_repository import create_roadmap_repository
from app.repositories.track_catalog import DEPARTMENT, TRACK, load_track_catalog, track_kind

OUT_PATH = MATCHES_PATH.parent / "combo_check.csv"
NO_JOB = SimpleNamespace(id="__none__", name="(직업 과목 없음)")


def status(builder, job, combo_key_, tracks, job_courses) -> str:
    """→ 문제 이름. 정상이면 빈 문자열"""
    try:
        placements = builder._build(job, combo_key_, tracks).placements
    except Exception as e:
        return f"오류: {type(e).__name__}: {e}"
    if not placements:
        return "빈 로드맵"
    if job_courses and not any(code in placements for code in job_courses):
        return "직업 과목이 하나도 안 들어감"
    return ""


def check(repo, finder, builder, catalog) -> tuple[list, dict]:
    """→ (문제 행 [직업, 세트, 상태, 해시], 개수)"""
    rows, count = [], {"직업": 0, "직업 쪽 조합": 0, "트랙 쪽 세트": 0}
    jobs = repo.list_jobs()
    for i, job in enumerate(jobs, 1):
        print(f"({i}/{len(jobs)}) {job.name}")
        count["직업"] += 1
        duties = repo.list_job_duties(job.id)
        courses = {c.course_id: c.weight for c in repo.list_roadmap_courses(job.id)}
        names = {d.id: d.name for d in duties}
        found: dict[str, list[str]] = {}
        for link in repo.list_links(duty_ids=list(names)):
            if link.duty_id in names:
                found.setdefault(link.course_id, []).append(names[link.duty_id])
        combos = finder.find(courses, found, list(names)) if courses else []
        if not combos:
            reason = "직무 없음" if not duties else "과목 없음" if not courses else "트랙 조합 없음"
            rows.append([job.name, "", reason, ""])
            continue
        for combo in combos:
            count["직업 쪽 조합"] += 1
            problem = status(builder, job, combo.key, finder.tracks_of(combo), courses)
            if problem:
                rows.append([job.name, " + ".join(combo.track_names), problem, roadmap_hash(job.id, combo.track_codes)])

    for codes in selectable_sets(catalog):
        count["트랙 쪽 세트"] += 1
        tracks = [catalog.tracks[c] for c in codes]
        problem = status(builder, NO_JOB, "+".join(codes), tracks, {})
        if problem:
            rows.append([NO_JOB.name, " + ".join(t.name for t in tracks), problem, ""])
    return rows, count


def selectable_sets(catalog) -> list[tuple]:
    """트랙 화면에서 고를 수 있는 세트: 전공 트랙 2개 + 학과 1개"""
    major = {code: t for code, t in catalog.tracks.items() if catalog.is_major(code)}
    pairs = combinations(sorted(c for c, t in major.items() if track_kind(t.name) == TRACK), COMBO_SIZE)
    return [*pairs, *((c,) for c, t in major.items() if track_kind(t.name) == DEPARTMENT)]


def empty_sets(job_finder, catalog) -> list:
    """추천 직업이 하나도 없는 세트 → [직업, 세트, 상태, 해시] 행"""
    return [["", " + ".join(catalog.tracks[c].name for c in codes), "추천 직업 없음", ""]
            for codes in selectable_sets(catalog) if not job_finder.find(list(codes))]


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    repo, graph, catalog = create_roadmap_repository(), get_graph(), load_track_catalog()
    # 같은 직업을 조합 수만큼 다시 읽지 않도록 기억
    repo.list_jobs = cache(repo.list_jobs)
    repo.list_job_duties = cache(repo.list_job_duties)
    repo.list_roadmap_courses = cache(repo.list_roadmap_courses)
    builder = ComboRoadmapBuilder(repo, catalog, store=None)      # filler 없음 = AI 호출 없음
    rows, count = check(repo, TrackComboFinder(catalog, graph), builder, catalog)

    print("\n트랙 선택 화면 확인 중...")
    job_finder = ComboJobFinder(catalog, repo, default_combo_store(repo, catalog), TrackComboFinder(catalog, graph))
    rows += empty_sets(job_finder, catalog)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["직업", "트랙 세트", "상태", "해시"])
        w.writerows(rows)

    summary: dict[str, int] = {}
    for row in rows:
        key = "오류" if row[2].startswith("오류") else row[2]
        summary[key] = summary.get(key, 0) + 1
    print("\n확인한 수: " + " / ".join(f"{k} {v}" for k, v in count.items()))
    print("문제 있는 것:" if summary else "문제 없음")
    for k, v in summary.items():
        print(f"  {k}: {v}개")
    print(f"확인: {OUT_PATH}")


if __name__ == "__main__":
    main()
