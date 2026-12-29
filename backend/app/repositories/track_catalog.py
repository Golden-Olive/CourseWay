"""트랙 교육과정 (지식그래프 생성 결과의 전체 파일에서 읽음)

읽는 파일 (시험 모드여도 항상 전체가 있음)
- output/nodes/track        : 전공 트랙 (코드, 이름, 구분)
- output/nodes/liberal_area, external_program : 교양 구분, 외부/학점인정 과정 (여기서는 트랙처럼 같이 읽고 category로 구분)
- output/nodes/course       : 과목 (학수번호, 이름, 학점, 학년 target_year, 선수 과목 글)
- output/edges/course_track, course_liberal, course_external : 과목 → 위 묶음 (이수구분 전필/전선/전기/교필..., 개설 학기 20261/20262)
* 확장자는 .parquet 우선, 없으면 .jsonl (graph_files.read_rows)

학기 번호 semester_no = (학년 - 1) × 2 + 개설 학기  (예: 3학년 2학기 → 6 = 3-2)
"""
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.repositories.graph_files import read_course_groups, read_rows

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "output"
MAJOR_CATEGORY = "전공/기타"
# 개설 과목이 1~2개뿐이라 추천 직업이 안 나오는 트랙·학과 (선택 목록·추천에서 제외)
EXCLUDED_CODES = {"T022", "T029", "O060"}  # 영상·애니메이션디자인트랙, 게임그래픽디자인트랙, SW융합학과

# 트랙 종류 (DB tracks.kind와 같은 값): 트랙 세트 추천은 트랙끼리 2개, 학과는 1개만
TRACK, DEPARTMENT, OTHER = "트랙", "학과", "기타"


def track_kind(name: str) -> str:
    """트랙 이름 → 트랙 / 학과 / 기타 (이름 끝으로 구분, 예: 웹공학트랙 → 트랙, AI응용학과 → 학과, SW연계전공 → 기타)"""
    name = (name or "").strip()
    if name.endswith(TRACK):
        return TRACK
    if name.endswith(DEPARTMENT):
        return DEPARTMENT
    return OTHER


@dataclass(frozen=True)
class Track:
    code: str
    name: str
    category: str              # 전공/기타, 교양, 외부/학점인정


@dataclass(frozen=True)
class CatalogCourse:
    code: str
    name: str
    credit: int | None
    year: int | None           # 학년 1~4 (없으면 None)
    prereq_text: str           # 선수 과목 (자유 글)


@dataclass(frozen=True)
class TrackCourse:
    course_id: str
    isu_type: str              # 전필, 전선, 전기, 교필, 선필교 ...
    term: int | None           # 개설 학기 1 / 2


def _to_int(value, low: int, high: int) -> int | None:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return n if low <= n <= high else None


def normalize_name(name: str) -> str:
    """과목 이름 비교용 (공백 빼고 소문자)"""
    return re.sub(r"\s+", "", name or "").lower()


def same_course_key(name: str) -> str:
    """같은 내용 과목 판단용 (예: '자료구조'와 '자료구조 및 실습'은 같은 과목으로 봄)"""
    key = normalize_name(name)
    for suffix in ("및실습", "실습"):
        if key.endswith(suffix) and len(key) > len(suffix):
            return key[: -len(suffix)]
    return key


class TrackCatalog:
    def __init__(self, tracks: dict[str, Track], courses: dict[str, CatalogCourse], members: list[tuple[str, str, str, int | None]]):
        self.tracks = tracks
        self.courses = courses
        self._by_track: dict[str, list[TrackCourse]] = {}
        self._by_course: dict[str, list[tuple[str, str, int | None]]] = {}
        for course, track, isu, term in members:
            if course not in courses or track not in tracks:
                continue
            self._by_track.setdefault(track, []).append(TrackCourse(course, isu, term))
            self._by_course.setdefault(course, []).append((track, isu, term))
        self._by_name: dict[str, set[str]] = {}
        for c in courses.values():
            self._by_name.setdefault(normalize_name(c.name), set()).add(c.code)

    # ---------------- 조회 ----------------
    def is_major(self, track_code: str) -> bool:
        return track_code not in EXCLUDED_CODES and self.tracks[track_code].category == MAJOR_CATEGORY

    def courses_of_track(self, track_code: str) -> list[TrackCourse]:
        return list(self._by_track.get(track_code, []))

    def tracks_of_course(self, course_code: str) -> list[tuple[str, str, int | None]]:
        """과목 → [(트랙 코드, 이수구분, 개설 학기)]"""
        return list(self._by_course.get(course_code, []))

    def offer_term(self, course_code: str) -> int | None:
        """개설 학기: 1학기만 열리면 1, 2학기만이면 2, 두 학기 다 열리거나 모르면 None"""
        terms = {t for _, _, t in self._by_course.get(course_code, []) if t}
        return terms.pop() if len(terms) == 1 else None

    def liberal_required(self) -> list[TrackCourse]:
        """교양필수 과목 (이수구분 교필)"""
        seen, out = set(), []
        for tcs in self._by_track.values():
            for tc in tcs:
                if tc.isu_type == "교필" and tc.course_id not in seen:
                    seen.add(tc.course_id)
                    out.append(tc)
        return out

    def semester_no(self, course_code: str, term: int | None = None) -> int | None:
        """학년 + 개설 학기 → 1~8 (term이 없으면 그 과목의 가장 이른 개설 학기)"""
        c = self.courses.get(course_code)
        if c is None or c.year is None:
            return None
        if term is None:
            terms = [t for _, _, t in self._by_course.get(course_code, []) if t]
            term = min(terms) if terms else 1
        return (c.year - 1) * 2 + term

    def prerequisites(self, course_code: str) -> set[str]:
        """선수 과목 글을 과목 이름과 맞춰서 찾은 과목 코드 (이름이 정확히 같을 때만, '~론'은 빼고 비교)"""
        c = self.courses.get(course_code)
        if c is None or not c.prereq_text.strip() or c.prereq_text.strip() == "없음":
            return set()
        found: set[str] = set()
        for token in re.split(r"[,/·\n()]|및|그리고|또는", c.prereq_text):
            key = normalize_name(token)
            for k in (key, key[:-1] if key.endswith("론") else None):
                if k and k in self._by_name:
                    found |= self._by_name[k]
        found.discard(course_code)
        return found


def load_track_catalog_from(output_dir: Path = OUTPUT_DIR) -> TrackCatalog:
    groups, memberships = read_course_groups(output_dir / "nodes", output_dir / "edges")
    tracks = {g["code"]: Track(g["code"], g["name"], g["category"]) for g in groups}
    courses = {
        r["course_code"].strip(): CatalogCourse(
            code=r["course_code"].strip(),
            name=r.get("name") or "",
            credit=_to_int(r.get("credit"), 0, 9),
            year=_to_int(r.get("target_year"), 1, 4),
            prereq_text=r.get("prerequisite_raw") or "",
        )
        for r in read_rows(output_dir / "nodes" / "course")
        if r.get("course_code")
    }
    members = []
    for r in memberships:
        term = str(r.get("semester") or "")[-1:]
        members.append((r["src"].strip(), r["dst"], r.get("isu_type") or "", int(term) if term in ("1", "2") else None))
    return TrackCatalog(tracks, courses, members)


@lru_cache
def load_track_catalog() -> TrackCatalog:
    return load_track_catalog_from(OUTPUT_DIR)
