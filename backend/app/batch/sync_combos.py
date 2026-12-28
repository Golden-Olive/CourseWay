"""DB에 저장된 직업별 트랙 세트를 지금 직무-과목 기준 계산 결과에 맞추기 (파이프라인 sets 단계, AI 호출 없음)

실행 (backend 폴더)
    python -m app.batch.sync_combos           # 읽기만: 빠진 세트 수 확인
    python -m app.batch.sync_combos --save    # DB에 저장 (먼저 DB 백업)
- 저장돼 있던 세트의 추천 이유는 그대로, 새 세트의 이유는 과목 근거로 만든 문장
- 저장돼 있었지만 계산에는 없는 세트도 지우지 않고 유지
- 바뀐 직업은 저장해 둔 기본 로드맵이 지워지고 다음 요청 때 다시 만들어짐
"""
import argparse
import logging

from app.batch.combo_explainer import ComboExplainer
from app.batch.track_combos import TrackComboFinder
from app.repositories.graph_repository import get_graph
from app.repositories.roadmap_repository import create_roadmap_repository
from app.repositories.track_catalog import load_track_catalog
from app.roadmap.factory import default_combo_store

SHOWN = 9                  # 화면에 보이는 개수 (frontend recommendApi.js MAX_CARDS)


def merge(computed: list, saved: list) -> list:
    """계산한 세트(순위·점수) + 저장된 이유 + 저장에만 있는 세트(맨 뒤)"""
    old = {c.key: c for c in saved}
    for c in computed:
        if c.key in old and old[c.key].reason:
            c.reason, c.reason_by = old[c.key].reason, old[c.key].reason_by
        else:
            c.reason, c.reason_by = ComboExplainer.rule_reason(c), "rule"
    keys = {c.key for c in computed}
    top = max((c.score for c in computed), default=0.0)
    extra = [c for c in saved if c.key not in keys]
    for c in extra:
        c.score = c.score * (top or 1.0)          # 저장된 점수는 비율이라 계산 점수 크기로 되돌림
    out = computed + extra
    for i, c in enumerate(out, 1):
        c.rank = i
    return out


def computed_combos(repo, finder, job_id: str) -> list:
    courses = {c.course_id: c.weight for c in repo.list_roadmap_courses(job_id)}
    if not courses:
        return []
    names = {d.id: d.name for d in repo.list_job_duties(job_id)}
    found: dict[str, list[str]] = {}
    for link in repo.list_links(duty_ids=list(names)):
        if link.duty_id in names:
            duties = found.setdefault(link.course_id, [])
            if names[link.duty_id] not in duties:
                duties.append(names[link.duty_id])
    return finder.find(courses, found, list(names))


def sync(repo, finder, store, save: bool) -> dict:
    count = {"직업": 0, "계산한 세트": 0, "저장된 세트": 0, "빠진 세트": 0, "저장에만 있는 세트": 0,
             "바뀐 직업": 0, "맞춘 뒤 세트": 0, "화면에 안 보이는 세트(10위부터)": 0}
    for job in repo.list_jobs():
        computed = computed_combos(repo, finder, job.id)
        saved = store.list_combos(job.id)
        have, want = {c.key for c in saved}, {c.key for c in computed}
        missing = want - have
        total = len(want | have)
        count["직업"] += 1
        count["계산한 세트"] += len(want)
        count["저장된 세트"] += len(have)
        count["빠진 세트"] += len(missing)
        count["저장에만 있는 세트"] += len(have - want)
        count["맞춘 뒤 세트"] += total
        count["화면에 안 보이는 세트(10위부터)"] += max(total - SHOWN, 0)
        if missing:
            count["바뀐 직업"] += 1
            print(f"- {job.name}: 저장 {len(have)} → {total}")
            if save:
                store.save_combos(job.id, merge(computed, saved))
    return count


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true", help="DB에 저장")
    args = parser.parse_args()
    repo, catalog = create_roadmap_repository(), load_track_catalog()
    count = sync(repo, TrackComboFinder(catalog, get_graph()), default_combo_store(repo, catalog), args.save)
    print("\n" + "\n".join(f"{k}: {v}" for k, v in count.items()))
    print("\n저장 완료. 옵션 없이 한 번 더 실행해서 '빠진 세트: 0'을 확인하세요." if args.save
          else "\n읽기만 했어요. 저장하려면 --save를 붙이세요.")


if __name__ == "__main__":
    main()
