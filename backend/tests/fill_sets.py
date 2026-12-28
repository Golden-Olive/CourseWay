"""추천 직업이 하나도 없는 트랙 세트·학과에 직업을 붙이고 로드맵을 만들어 저장.

    python -m tests.fill_sets            # 미리보기 (어떤 직업을 붙일지만, AI·저장 없음)
    python -m tests.fill_sets --save     # DB에 저장 (빈 학기 채우기에 AI 비용)

붙이는 직업: 세트의 트랙 중 쓰는 직업이 가장 적은 트랙(디자인 트랙)의 과목을 쓰는 직업
             쓰는 직업이 아예 없으면 MANUAL_JOBS에 적은 직업
"""
import argparse
import logging

from app.batch.track_combos import TrackComboFinder
from app.batch.track_jobs import ComboJobFinder
from app.domain.track_combo import ComboEvidence, TrackCombo, combo_key
from app.repositories.graph_repository import get_graph
from app.repositories.roadmap_repository import create_roadmap_repository
from app.repositories.track_catalog import DEPARTMENT, TRACK, load_track_catalog, track_kind
from app.roadmap.factory import build_service, default_combo_store
from tests.check_combos import selectable_sets

# 과목을 쓰는 직업이 없는 세트: 사람이 정한 직업 (NCS 연결이 아님)
MANUAL_JOBS = {"SW융합학과": ["UI/UX 개발자"]}
MAX_JOBS = 3


def set_names(catalog, codes) -> list[str]:
    return [catalog.tracks[c].name for c in codes]


def pick_jobs(repo, catalog, codes) -> tuple[list, bool]:
    """→ (붙일 직업 [(직업, {과목 코드: 기여도})], 사람이 정한 것인지)"""
    jobs = repo.list_jobs()
    courses = {j.id: {c.course_id: c.weight for c in repo.list_roadmap_courses(j.id)} for j in jobs}
    candidates = []
    for code in codes:
        ids = {tc.course_id for tc in catalog.courses_of_track(code)}
        users = [(j, {c: w for c, w in courses[j.id].items() if c in ids}) for j in jobs]
        users = [(j, used) for j, used in users if used]
        if users:
            candidates.append(users)
    if candidates:
        users = min(candidates, key=len)
        users.sort(key=lambda x: (-sum(x[1].values()), x[0].name))
        return users[:MAX_JOBS], False
    names = MANUAL_JOBS.get(" + ".join(set_names(catalog, codes)), [])
    ids = [tc.course_id for c in codes for tc in catalog.courses_of_track(c)]
    return [(j, {i: 0.0 for i in ids}) for j in jobs if j.name in names], True


def make_combo(catalog, codes, used: dict, manual: bool) -> TrackCombo:
    """트랙 선택 쪽에서 붙이는 조합 (근거 = 그 직업이 쓰는 과목, 직접 정한 것은 그 학과 과목)"""
    codes = sorted(codes)
    names = set_names(catalog, codes)
    evidence = []
    for code in codes:
        for tc in catalog.courses_of_track(code):
            if tc.course_id in used:
                c = catalog.courses.get(tc.course_id)
                isu = next((i for t, i, _ in catalog.tracks_of_course(tc.course_id) if t == code), "")
                evidence.append(ComboEvidence(code, catalog.tracks[code].name, tc.course_id,
                                              c.name if c else tc.course_id, isu, round(used[tc.course_id], 4), (),
                                              "직접 지정" if manual else "직업 관련"))
    kind = DEPARTMENT if len(codes) == 1 and track_kind(names[0]) == DEPARTMENT else TRACK
    return TrackCombo(key=combo_key(codes), track_codes=codes, track_names=names, score=0.0,
                      how="직접 지정" if manual else "한쪽 트랙 기준", evidence=evidence, kind=kind,
                      reason=reason_of(names, evidence, manual), reason_by="rule")


def reason_of(names, evidence, manual: bool) -> str:
    courses = ", ".join(list(dict.fromkeys(e.course_name for e in evidence))[:2])
    if manual:
        return f"{' + '.join(names)}의 {courses} 과목으로 소프트웨어 기초를 다지고 시작할 수 있는 직업이에요."
    used = " + ".join(dict.fromkeys(e.track_name for e in evidence))
    return f"{used}의 {courses} 과목이 이 직업에 쓰여서, 그 과목을 기준으로 추천했어요."


def fill(repo, catalog, service, store, finder, save: bool) -> int:
    """→ 직업을 붙이지 못한 세트 수"""
    empty = [list(codes) for codes in selectable_sets(catalog) if not finder.find(list(codes))]
    print(f"추천 직업이 없는 세트 {len(empty)}개")
    left = 0
    for codes in empty:
        label = " + ".join(set_names(catalog, codes))
        picked, manual = pick_jobs(repo, catalog, codes)
        print(f"- {label} → {', '.join(j.name for j, _ in picked) or '붙일 직업 없음'}{' (직접 지정)' if manual else ''}")
        if not picked:
            left += 1
            continue
        if not save:
            continue
        done = 0
        for job, used in picked:
            try:
                # 1. 기존 추천 세트가 먼저 저장돼 있어야 함 (없는데 붙이면 이 세트 하나만 남음)
                report = service.analyze_job(job)
                if not report.done or not store.list_combos(job.id):
                    print(f"    실패: {job.name} 직업 분석이 끝나지 않음")
                    continue
                # 2. 맨 뒤 순위로 붙이고 3. 로드맵을 만들어 저장
                if store.append_combo(job.id, make_combo(catalog, codes, used, manual)) is None:
                    print(f"    실패: {job.name}에 세트를 못 붙임 (DB tracks에 트랙이 있는지 확인)")
                    continue
                service.get_set_roadmap(job, codes)
                done += 1
                print(f"    저장: {job.name}")
            except Exception as e:
                print(f"    실패: {job.name} - {type(e).__name__}: {e}")
        if not done:
            left += 1
            continue
        # 4. 트랙 화면의 추천 이유도 저장 (열 때 AI가 새로 쓰지 않게)
        matches = finder.find(codes)
        reasons = {j.id: reason_of(set_names(catalog, sorted(codes)), make_combo(catalog, codes, used, manual).evidence,
                                   manual) for j, used in picked}
        for m in matches:
            m.reason, m.reason_by = reasons.get(m.job_id, ""), "rule"
        store.save_track_jobs(sorted(codes), matches)
    return left


def main() -> None:
    parser = argparse.ArgumentParser(description="추천 직업 없는 세트 채우기")
    parser.add_argument("--save", action="store_true", help="DB에 저장")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(message)s")

    repo, graph, catalog = create_roadmap_repository(), get_graph(), load_track_catalog()
    store = default_combo_store(repo, catalog)
    finder = ComboJobFinder(catalog, repo, store, TrackComboFinder(catalog, graph))
    service = build_service(repo, combo_store=store) if args.save else None
    left = fill(repo, catalog, service, store, finder, args.save)
    print(f"\n직업을 못 붙인 세트: {left}개")
    print("저장 완료" if args.save else "미리보기라서 DB에는 저장하지 않았습니다. 저장하려면 --save를 붙이세요.")


if __name__ == "__main__":
    main()
