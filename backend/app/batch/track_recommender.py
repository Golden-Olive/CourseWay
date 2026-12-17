"""추천 트랙 고르기 (CRAG가 뽑은 직업 관련 과목 → 그 과목이 속한 전공 트랙 상위 N개, 기본 2개)

점수 = 직업 관련 과목이 그 트랙에 있으면 기여도(weight)를 더함 (그 트랙에서 전필이면 × 1.5)
트랙이 N개가 안 되면 순서대로 더 찾음
1. 그래프 확장: 직업의 직무에 연결된 다른 과목(직무 → 능력단위 ← 과목)도 기여도 × 0.5로 점수에 더함
2. 비슷한 트랙: 이미 고른 트랙과 과목을 가장 많이 같이 가진 전공 트랙
* 교양·외부 트랙은 추천하지 않음 (전공/기타만)
"""
import logging
from collections import defaultdict

from app.repositories.graph_repository import GraphRepository
from app.repositories.track_catalog import Track, TrackCatalog

logger = logging.getLogger(__name__)

REQUIRED_BONUS = 1.5
EXPAND_FACTOR = 0.5


class TrackRecommender:
    def __init__(self, catalog: TrackCatalog, graph: GraphRepository | None = None, top_n: int = 2):
        self._catalog = catalog
        self._graph = graph
        self._top_n = top_n

    def _add(self, scores: dict[str, float], course: str, weight: float) -> None:
        for track, isu, _ in self._catalog.tracks_of_course(course):
            if self._catalog.is_major(track):
                scores[track] += weight * (REQUIRED_BONUS if isu == "전필" else 1.0)

    def _ranked(self, scores: dict[str, float]) -> list[str]:
        return [t for t, s in sorted(scores.items(), key=lambda x: (-x[1], x[0])) if s > 0]

    def recommend(self, job_courses: dict[str, float], duty_ids: list[str]) -> list[Track]:
        scores: dict[str, float] = defaultdict(float)
        for course, weight in job_courses.items():
            self._add(scores, course, max(weight, 0.01))
        how = "직업 관련 과목"

        # 1. 그래프 확장
        if len(self._ranked(scores)) < self._top_n and self._graph is not None:
            for duty in duty_ids:
                for course in self._graph.course_codes_of_duty(duty):
                    if course not in job_courses:
                        self._add(scores, course, self._graph.course_weight_of_duty(duty, course) * EXPAND_FACTOR)
            how += " + 직무 그래프 확장"

        picked = self._ranked(scores)[: self._top_n]

        # 2. 비슷한 트랙 (과목을 많이 같이 가진 전공 트랙)
        if picked and len(picked) < self._top_n:
            base = {tc.course_id for t in picked for tc in self._catalog.courses_of_track(t)}
            overlap = {
                t: len(base & {tc.course_id for tc in self._catalog.courses_of_track(t)})
                for t in self._catalog.tracks if t not in picked and self._catalog.is_major(t)
            }
            picked += [t for t, n in sorted(overlap.items(), key=lambda x: (-x[1], x[0])) if n > 0][: self._top_n - len(picked)]
            how += " + 비슷한 트랙"

        tracks = [self._catalog.tracks[t] for t in picked]
        logger.info("    [추천 트랙] %s (%s)", ", ".join(t.name for t in tracks) or "없음", how)
        return tracks
