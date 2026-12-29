"""트랙 선택 → 직업 추천 (직업 선택 → 트랙 세트 추천의 반대 방향, LLM 없음)

직업 선택 쪽 경로를 거꾸로 따라감 (지식그래프, 직업 181개를 하나씩 분석하지 않음)
    직업 선택: 직업 → 직무 → 능력단위 ← 과목 → 트랙
    트랙 선택: 트랙 → 과목 → 능력단위 ← 직무 ← 직업   (graph.job_links_of_course)

1. 고른 세트 확인 (DB tracks.kind 규칙과 같음): 트랙(…트랙) 2개 또는 학과(…학과) 1개
2. 세트의 과목마다 → 그 과목이 기여하는 직업·직무 (과목의 직무 기여도 0~1)
3. 직업 점수 = 과목마다 (기여도 중 최고 × 그 트랙에서 전필이면 1.5) 의 합
   - 직업 선택 쪽 트랙 점수와 같은 규칙 (기여도 × 전필 보너스 합)
   - 한 과목이 두 트랙에 다 있으면 보너스가 큰 쪽 하나만 셈
4. 점수 0인 직업은 뺌, 점수 높은 순서 (같으면 직업 이름 순서)
5. 직업마다 근거(어느 트랙의 어떤 과목이 이 직업의 어떤 직무에 기여하는지)를 남김 → 추천 이유(TrackJobExplainer)와 화면에 씀
* known_jobs를 주면 그 직업만 (DB jobs에 있는 직업만 추천)
"""
import logging

from app.domain.track_combo import JobEvidence, JobMatch, TrackCombo, combo_key
from app.repositories.graph_repository import GraphRepository
from app.repositories.track_catalog import DEPARTMENT, TRACK, TrackCatalog, track_kind

from .track_recommender import REQUIRED_BONUS

logger = logging.getLogger(__name__)


class TrackSelectionError(ValueError):
    """고른 트랙이 규칙(트랙 2개 또는 학과 1개)에 안 맞음"""


class TrackJobFinder:
    def __init__(self, catalog: TrackCatalog, graph: GraphRepository, known_jobs: set[str] | None = None):
        self._cat = catalog
        self._graph = graph
        self._known = known_jobs

    def check(self, track_codes: list[str]) -> list[str]:
        """세트 확인 → 정렬한 트랙 코드 (조합 키와 같은 순서). 규칙에 안 맞으면 TrackSelectionError"""
        codes = sorted(set(track_codes))
        missing = [c for c in codes if c not in self._cat.tracks]
        if missing:
            raise TrackSelectionError(f"없는 트랙입니다: {', '.join(missing)}")
        kinds = [track_kind(self._cat.tracks[c].name) for c in codes]
        if len(codes) == 2 and kinds == [TRACK, TRACK]:
            return codes
        if len(codes) == 1 and kinds == [DEPARTMENT]:
            return codes
        raise TrackSelectionError("트랙은 2개, 학과는 1개만 고를 수 있어요: "
                                  + ", ".join(self._cat.tracks[c].name for c in codes))

    def find(self, track_codes: list[str]) -> list[JobMatch]:
        codes = self.check(track_codes)
        # 세트의 과목 → (보너스, 트랙 코드, 이수구분): 두 트랙에 다 있으면 보너스 큰 쪽
        courses: dict[str, tuple[float, str, str]] = {}
        for t in codes:
            for tc in self._cat.courses_of_track(t):
                bonus = REQUIRED_BONUS if tc.isu_type == "전필" else 1.0
                if tc.course_id not in courses or bonus > courses[tc.course_id][0]:
                    courses[tc.course_id] = (bonus, t, tc.isu_type)

        # 직업 → 과목 → (최고 기여도, 직무 이름들)
        names: dict[str, str] = {}
        by_job: dict[str, dict[str, tuple[float, list[str]]]] = {}
        for course in sorted(courses):
            for job, job_name, _, duty_name, weight in self._graph.job_links_of_course(course):
                if self._known is not None and job not in self._known:
                    continue
                names[job] = job_name
                best, duties = by_job.setdefault(job, {}).get(course, (0.0, []))
                if duty_name not in duties:
                    duties.append(duty_name)
                by_job[job][course] = (max(best, weight), duties)

        matches = []
        for job, per_course in by_job.items():
            evidence = []
            for course, (weight, duties) in per_course.items():
                bonus, track, isu = courses[course]
                evidence.append(JobEvidence(track, self._cat.tracks[track].name, course, self._course_name(course),
                                            isu, round(weight * bonus, 4), tuple(duties)))
            evidence.sort(key=lambda e: (-e.weight, e.course_code))
            score = round(sum(e.weight for e in evidence), 4)
            if score > 0:
                matches.append(JobMatch(job_id=job, job_name=names[job], score=score, evidence=evidence))
        matches.sort(key=lambda m: (-m.score, m.job_name))
        for rank, m in enumerate(matches, 1):
            m.rank = rank
        logger.info("    [직업 추천] %s: 과목 %d개 → 직업 %d개%s",
                    " + ".join(self._cat.tracks[c].name for c in codes), len(courses), len(matches),
                    f", 1위 {matches[0].job_name}" if matches else "")
        return matches

    def _course_name(self, code: str) -> str:
        c = self._cat.courses.get(code)
        return c.name if c else code


# ======================================================================
# 직업 선택 쪽과 같은 조합을 거꾸로 찾기
#   - 직업 화면에 "모바일 + 웹"이 있는 직업은 트랙 화면의 "모바일 + 웹"에도 반드시 나옴
#   - 저장한 조합이 있으면 그것 (직업 화면이 보여 주는 것), 없으면 직업 분석과 같은 계산을 DB 과목으로
# ======================================================================
class ComboJobFinder(TrackJobFinder):
    def __init__(self, catalog: TrackCatalog, repo, store, combo_finder):
        super().__init__(catalog, graph=None)
        self._repo = repo
        self._store = store
        self._combos = combo_finder

    def find(self, track_codes: list[str]) -> list[JobMatch]:
        codes = self.check(track_codes)
        key = combo_key(codes)
        matches = []
        for job in self._repo.list_jobs():
            combo = next((c for c in self._combos_of(job.id) if c.key == key), None)
            if combo is None:
                continue
            evidence: dict[str, JobEvidence] = {}       # 과목마다 1개 (두 트랙에 다 있으면 점수가 큰 쪽)
            for e in sorted(combo.evidence, key=lambda e: (-e.weight, e.course_code, e.track_code)):
                evidence.setdefault(e.course_code, JobEvidence(
                    e.track_code, e.track_name, e.course_code, e.course_name, e.isu_type, e.weight, e.duties))
            score = round(sum(e.weight for e in evidence.values()), 4)
            matches.append(JobMatch(job_id=job.id, job_name=job.name, score=score, evidence=list(evidence.values())))
        matches.sort(key=lambda m: (-m.score, m.job_name))
        for rank, m in enumerate(matches, 1):
            m.rank = rank
        logger.info("    [직업 추천] %s: 직업 %d개%s", " + ".join(self._cat.tracks[c].name for c in codes),
                    len(matches), f", 1위 {matches[0].job_name}" if matches else "")
        return matches

    def _combos_of(self, job_id: str) -> list[TrackCombo]:
        saved = self._store.list_combos(job_id)
        if saved:
            return saved
        courses = {c.course_id: c.weight for c in self._repo.list_roadmap_courses(job_id)}
        if not courses:
            return []
        names = {d.id: d.name for d in self._repo.list_job_duties(job_id)}
        course_duties: dict[str, list[str]] = {}
        for link in self._repo.list_links(duty_ids=list(names)):
            found = course_duties.setdefault(link.course_id, [])
            if names.get(link.duty_id) and names[link.duty_id] not in found:
                found.append(names[link.duty_id])
        return self._combos.find(courses, course_duties, list(names))

