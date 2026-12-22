"""트랙 조합 뽑기 (직업 관련 과목 → 트랙 2개 세트 + 학과 1개, 전부 점수순)

기존 TrackRecommender(트랙 2개 하나만 고름)를 넓힌 것 — 점수 규칙은 같음
1. 트랙 점수: 직업 관련 과목(CRAG가 뽑은 과목)이 그 트랙에 있으면 기여도를 더함 (그 트랙에서 전필이면 × 1.5)
2. 후보 트랙이 2개가 안 되면 순서대로 더 찾음
   - 직무 그래프 확장: 직업의 직무에 연결된 다른 과목(직무 → 능력단위 ← 과목)을 기여도 × 0.5로
   - 비슷한 트랙: 후보 트랙과 과목을 같이 가진 트랙 (점수 0, 짝으로만 씀, 같이 가진 과목이 많은 순서)
   - 그래도 짝이 없으면 그 트랙은 세트를 못 만듦 (트랙은 2개 세트만)
3. 조합 만들기 (DB tracks.kind 규칙: 트랙 세트는 트랙끼리, 학과는 1개만)
   - 트랙(이름이 …트랙): 후보 트랙으로 만들 수 있는 2개짜리 세트 전부, 점수 = 두 트랙 점수의 합
   - 학과(이름이 …학과): 학과 1개짜리, 점수 = 그 학과 점수 → 세트보다 점수가 높으면 그 앞에 옴
   - 그 밖(SW연계전공 등)은 추천하지 않음
   - 점수가 0인 조합은 뺌, 점수 높은 순서 (같으면 비슷한 트랙이 과목을 많이 같이 가진 순서, 그다음 키 순서)
4. 조합마다 근거(어느 트랙에 어떤 직업 관련 과목이 있는지, 어느 직무에서 나왔는지)를 남김 → 설명(ComboExplainer)과 화면에 씀
* 교양·외부 트랙은 추천하지 않음 (전공/기타만)
"""
import logging
from collections import defaultdict
from itertools import combinations

from app.domain.track_combo import ComboEvidence, TrackCombo, combo_key
from app.repositories.graph_repository import GraphRepository
from app.repositories.track_catalog import DEPARTMENT, TRACK, Track, TrackCatalog, track_kind

from .track_recommender import EXPAND_FACTOR, REQUIRED_BONUS

logger = logging.getLogger(__name__)

COMBO_SIZE = 2


class TrackComboFinder:
    def __init__(self, catalog: TrackCatalog, graph: GraphRepository | None = None):
        self._cat = catalog
        self._graph = graph

    def find(self, job_courses: dict[str, float], course_duties: dict[str, list[str]],
             duty_ids: list[str]) -> list[TrackCombo]:
        """job_courses: 과목 코드 → 기여도, course_duties: 과목 코드 → 그 과목을 뽑은 직무 이름"""
        # 트랙 → 과목 → 근거 (점수에 더하는 값)
        by_track: dict[str, dict[str, ComboEvidence]] = defaultdict(dict)

        def add(course: str, weight: float, how: str) -> None:
            for track, isu, _ in self._cat.tracks_of_course(course):
                if not self._cat.is_major(track):
                    continue
                value = weight * (REQUIRED_BONUS if isu == "전필" else 1.0)
                old = by_track[track].get(course)
                if old is None or value > old.weight:
                    by_track[track][course] = ComboEvidence(
                        track, self._cat.tracks[track].name, course, self._course_name(course), isu,
                        round(value, 4), tuple(course_duties.get(course, ())), how)

        for course, weight in job_courses.items():
            add(course, max(weight, 0.01), "직업 관련")
        how = "직업 관련 과목"

        if len(by_track) < COMBO_SIZE and self._graph is not None:
            for duty in duty_ids:
                for course in self._graph.course_codes_of_duty(duty):
                    if course not in job_courses:
                        add(course, self._graph.course_weight_of_duty(duty, course) * EXPAND_FACTOR, "직무 그래프 확장")
            how += " + 직무 그래프 확장"

        track_score = {t: sum(ev.weight for ev in evs.values()) for t, evs in by_track.items()}
        kind = {t: track_kind(self._cat.tracks[t].name) for t in self._cat.tracks}
        tracks = [t for t in by_track if kind[t] == TRACK]
        departments = [t for t in by_track if kind[t] == DEPARTMENT]
        overlap: dict[str, int] = {}
        if tracks and len(tracks) < COMBO_SIZE:
            base = {tc.course_id for t in tracks for tc in self._cat.courses_of_track(t)}
            for t in self._cat.tracks:
                if t not in tracks and kind[t] == TRACK and self._cat.is_major(t):
                    n = len(base & {tc.course_id for tc in self._cat.courses_of_track(t)})
                    if n:
                        overlap[t] = n
            tracks += list(overlap)
            how += " + 비슷한 트랙"

        groups = [(g, TRACK) for g in combinations(sorted(tracks), COMBO_SIZE)] + [((d,), DEPARTMENT) for d in sorted(departments)]
        combos = []
        for group, group_kind in groups:
            score = round(sum(track_score.get(t, 0.0) for t in group), 4)
            if score <= 0:
                continue
            evidence = sorted((ev for t in group for ev in by_track.get(t, {}).values()),
                              key=lambda e: (-e.weight, e.track_code, e.course_code))
            covered = {ev.course_code for ev in evidence}
            combos.append(TrackCombo(
                key=combo_key(group), track_codes=list(group), track_names=[self._cat.tracks[t].name for t in group],
                score=score, how=how, evidence=evidence, kind=group_kind,
                missing_courses=[self._course_name(c) for c in sorted(job_courses, key=lambda c: -job_courses[c])
                                 if c not in covered]))
        combos.sort(key=lambda c: (-c.score, -sum(overlap.get(t, 0) for t in c.track_codes), c.key))
        for i, c in enumerate(combos, 1):
            c.rank = i
        logger.info("    [트랙 조합] 후보 트랙 %d개 · 학과 %d개 → 조합 %d개 (%s)%s", len(tracks), len(departments),
                    len(combos), how, f", 1위 {' + '.join(combos[0].track_names)}" if combos else "")
        return combos

    def tracks_of(self, combo: TrackCombo) -> list[Track]:
        """조합의 트랙 객체 (로드맵 만들 때 RoadmapComposer에 넘김)"""
        return [self._cat.tracks[c] for c in combo.track_codes if c in self._cat.tracks]

    def _course_name(self, code: str) -> str:
        c = self._cat.courses.get(code)
        return c.name if c else code
