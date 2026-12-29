"""로드맵에 넣을 과목 고르기 (학기 배치 전 단계)

넣는 순서 (앞에서 넣은 과목이 우선, 이름이 같은 과목은 하나만)
* 이름이 같은 과목 = 공백 무시, '및 실습' 무시 (예: 자료구조 / 자료구조 및 실습)
학년 없는 과목: 학년 제한 없이 학점이 적은 학기부터 (기여도 높은 과목 먼저), 캡스톤만 4학년
1. 직업 관련 과목  : CRAG가 뽑은 과목 (duty_courses)
2. 교양필수        : 이수구분 교필
3. 추천 트랙 필수   : 추천 트랙 2개의 전필, 전기
4. 선수 과목        : 1~3 과목의 선수 과목 (선수 과목 글을 과목 이름과 맞춘 것)
5. 트랙 전공선택    : 추천 트랙의 전선을 학년 순으로, 교육과정 학기가 목표 학점(기본 18)을 안 넘을 때만
학기·학점: 그래프 파일(TrackCatalog)에서 읽음 (DB 교육과정은 안 읽음), 실제 배치(21학점 규칙)는 RoadmapPlanner가 함
개설 학기(term): 1학기만 / 2학기만 열리는 과목은 그 학기 쪽으로만 옮길 수 있게 표시 (교양필수는 아무 학기나)
영어커뮤니케이션: 독해/작문, 청취/회화 Ⅰ·Ⅱ·Ⅲ 중 학생이 하나씩 고르므로 Ⅱ만 넣고 학기 고정
  - 독해/작문 Ⅱ → 1-1, 청취/회화 Ⅱ → 1-2
"""
import logging
import re

from app.domain.models import RoadmapCourse
from app.repositories.track_catalog import Track, TrackCatalog, same_course_key

logger = logging.getLogger(__name__)


ENGLISH = "영어커뮤니케이션"
ENGLISH_FIXED = {"독해/작문": 1, "청취/회화": 2}     # 넣는 과목(Ⅱ)과 고정 학기 (1 = 1-1, 2 = 1-2)


def english_slot(name: str) -> int | None | bool:
    """영어커뮤니케이션 과목 → 고정 학기 (Ⅱ), 빼야 하면 False (Ⅰ·Ⅲ), 영어커뮤니케이션이 아니면 None"""
    compact = re.sub(r"\s+", "", name or "")
    if not compact.startswith(ENGLISH):
        return None
    if not re.search(r"(Ⅱ|II|2)$", compact):
        return False
    for kind, semester_no in ENGLISH_FIXED.items():
        if kind in compact:
            return semester_no
    return False


class RoadmapComposer:
    def __init__(self, catalog: TrackCatalog, target_credits: int = 18):
        self._catalog = catalog
        self._target = target_credits

    def compose(self, job_courses: list[RoadmapCourse], tracks: list[Track]) -> tuple[list[RoadmapCourse], dict[str, set[str]]]:
        """→ (로드맵 과목 목록, {과목: 선수 과목들} 학기 순서 지키기용)"""
        cat = self._catalog
        track_codes = [t.code for t in tracks]
        chosen: dict[str, RoadmapCourse] = {}
        names: set[str] = set()
        load: dict[int, int] = {}

        def term_in_tracks(code: str) -> int | None:
            for track, _, term in cat.tracks_of_course(code):
                if track in track_codes and term:
                    return term
            return None

        def add(code: str, reason: str, required: bool, weight: float = 0.0, semester_no: int | None = None,
                credit: int | None = None, check_target: bool = False, prefer: tuple[int, int] = (1, 8),
                flexible: bool = False, fixed: bool = False) -> bool:
            c = cat.courses.get(code)
            name = same_course_key(c.name) if c else code
            if code in chosen or name in names:
                return False
            sem = semester_no if semester_no is not None else cat.semester_no(code, term_in_tracks(code))
            cr = credit if credit is not None else (c.credit if c else None)
            if sem is None and c and "캡스톤" in c.name:
                prefer = (7, 8)          # 학년 없는 캡스톤은 4학년
            if check_target and (sem is None or load.get(sem, 0) + (cr or 0) > self._target):
                return False
            chosen[code] = RoadmapCourse(code, cr, sem, required, weight, reason, prefer,
                                         term=cat.offer_term(code), flexible=flexible, fixed=fixed)
            names.add(name)
            if sem is not None:
                load[sem] = load.get(sem, 0) + (cr or 0)
            return True

        def isu_in_tracks(code: str) -> str | None:
            for track, isu, _ in cat.tracks_of_course(code):
                if track in track_codes:
                    return isu
            return None

        # 1. 직업 관련 과목 (과목·기여도만 받고, 학기·학점은 그래프 파일에서)
        for c in sorted(job_courses, key=lambda c: -c.weight):
            add(c.course_id, "직업 관련", required=isu_in_tracks(c.course_id) in ("전필", "전기"),
                weight=c.weight)
        # 2. 교양필수 (아무 학기에나 옮길 수 있음, 영어커뮤니케이션은 Ⅱ만 고정 학기에)
        for tc in cat.liberal_required():
            c = cat.courses.get(tc.course_id)
            slot = english_slot(c.name if c else "")
            if slot is False:
                continue
            if slot is not None:
                add(tc.course_id, "교양필수", required=True, semester_no=slot, fixed=True)
            else:
                add(tc.course_id, "교양필수", required=True, semester_no=cat.semester_no(tc.course_id, tc.term),
                    flexible=True)
        # 3. 추천 트랙 전필, 전기
        for t in tracks:
            for tc in cat.courses_of_track(t.code):
                if tc.isu_type in ("전필", "전기"):
                    add(tc.course_id, f"{t.name} {tc.isu_type}", required=True,
                        semester_no=cat.semester_no(tc.course_id, tc.term))
        # 4. 선수 과목 (직업 관련 + 필수 과목의 선수)
        #    이름이 같은 과목이 여러 개면: 추천 트랙에 있는 것 → 학기가 이른 것 순으로 하나
        for code in list(chosen):
            candidates = [p for p in cat.prerequisites(code) if cat.semester_no(p, term_in_tracks(p)) is not None]
            candidates.sort(key=lambda p: (term_in_tracks(p) is None, cat.semester_no(p, term_in_tracks(p)), p))
            for pre in candidates:
                add(pre, f"선수: {cat.courses[code].name if code in cat.courses else code}", required=False, weight=0.5)
        # 5. 추천 트랙 전선 (학년 순, 목표 학점까지)
        for t in tracks:
            electives = sorted(
                (tc for tc in cat.courses_of_track(t.code) if tc.isu_type == "전선"),
                key=lambda tc: (cat.semester_no(tc.course_id, tc.term) or 99, tc.course_id),
            )
            for tc in electives:
                add(tc.course_id, f"{t.name} 전선", required=False, weight=0.1,
                    semester_no=cat.semester_no(tc.course_id, tc.term), check_target=True)

        prereqs = {code: cat.prerequisites(code) & chosen.keys() for code in chosen}
        logger.info("    [로드맵 과목] %d개 (%s)", len(chosen), ", ".join(
            f"{r} {n}" for r, n in _count_reasons(chosen.values())))
        return list(chosen.values()), {k: v for k, v in prereqs.items() if v}


def _count_reasons(courses) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for c in courses:
        key = c.reason.split(" ")[-1] if c.reason.endswith(("전필", "전기", "전선")) else c.reason.split(":")[0]
        counts[key] = counts.get(key, 0) + 1
    return list(counts.items())
