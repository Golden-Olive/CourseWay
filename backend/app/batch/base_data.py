"""배치 기본 데이터 적재

배치 결과(duty_courses, roadmap_courses, job_track_matches)는 DB 번호(id)로 직무·과목·트랙을 가리킴
→ 저장하기 전에 그 직무·과목·트랙 행이 DB에 있어야 함

1. BaseDataWriter (배치가 씀, 기본)
   - 저장 직전에 이번 결과가 가리키는 직무·과목·트랙만 파일에서 읽어서 DB에 넣음
   - 과목을 넣을 때 그 과목이 속한 트랙과 이수구분(course_tracks)도 같이 넣음 (화면 필수 표시용)
   - 과목의 권장 학기(curriculum_courses)와 선수 과목(course_prerequisites)도 같이 넣음 (검색의 과목 정보·트랙 카드용)
     * 선수 과목은 두 과목이 모두 DB에 있을 때만 들어감 (나중에 선수 과목이 들어오면 그때 연결)
2. load_base_data (전체 적재)
   - data_pipeline(데이터 사전 준비) 전체 실행에서 한 번 실행 (검색이 모든 직무·과목·트랙을 DB에서 찾을 수 있게)
   - 아래 표 전부를 파일 전체로 채움 (선수 과목 포함)

input·그래프 파일 → DB (그래프 파일은 .parquet 우선, 없으면 .jsonl)
- jobs는 넣지 않음 → 팀원 코드 python -m app.job_import 가 넣음 (먼저 실행해야 함)
- ncs_duties        ← input/ncs_clpos_unit.csv,
                      input/ncs_ksa_ability_attitude.csv (세분류코드 → code, 세분류명, 대·중·소분류명)
- courses           ← output/nodes/course              (학수번호, 과목명, 학점, 설명 description = 과목 개요 overview)
                      * 설명은 넣기 직전에 짧게 요약해서 넣음 (course_summarizer.py, 그래프 파일 원문은 그대로)
                      * input에 과목 파일(courses.json)이 없어서 그래프 생성 결과를 씀
- departments       ← 임시 학과 1개 ("임시학과")
- tracks            ← output/nodes/track + liberal_area + external_program (이름, 임시학과 소속, kind 트랙/학과/기타) → 배치가 job_track_matches에 트랙 세트 저장할 때 씀
                      * DB에는 교양 구분·외부 과정도 tracks 행으로 넣음 (course_tracks의 교양필수 표시에 필요, kind는 기타라 세트 추천에는 안 쓰임)
- course_tracks     ← output/edges/course_track + course_liberal + course_external (과목 ↔ 묶음 + 이수구분) → 서버가 필수 과목 표시에 씀
                      * 이수구분 → category: 전필 → 전공필수, 교필 → 교양필수,
                        전선·전기·MD전선·복전선 → 전공선택, 선필교·일교 → 교양선택, 그 외 → 일반선택
                      * 같은 과목·트랙이 여러 번 있으면 필수 쪽을 남김
- curriculum_courses← output/nodes/course.jsonl의 target_year (학년 1~4), 적용 연도는 load_curriculum_year (하드코딩 없음)
                    + output/edges/course_track.jsonl의 semester (개설 학기 20261 / 20262)
                      * semester_no = (학년 - 1) × 2 + 학기  (예: 3학년 1학기 → 5 = 3-1)
                      * 두 학기 다 열리면 1학기 기준
                      * 학년이 없는 과목(대부분 교양)은 학기를 몰라서 넣지 않음

여러 번 실행해도 됨 (같은 code는 이름만 갱신, 새 것만 추가)
실행: backend 폴더에서
    python -m app.batch.build_links ...   # 필요한 것만 저장 직전에 자동으로 넣음 (BaseDataWriter)
    python -m app.batch.base_data         # 전체 적재 (직무·과목·트랙·이수구분·권장 학기·선수 과목)
    python -m app.batch.base_data --curriculum   # DB에 있는 과목의 권장 학기·선수 과목만 채움
"""
import logging

from sqlalchemy import bindparam, text

from app.helpers.config import DATA_DIR, GRAPH_DIR
from app.repositories.graph_files import read_course_groups, read_rows
from app.repositories.ncs_files import NCS_FILES, read_csv   # NCS 파일 읽기 (검색과 같이 씀)
from app.repositories.roadmap_repository import create_db_engine
from app.repositories.track_catalog import track_kind

logger = logging.getLogger(__name__)

INPUT_DIR = DATA_DIR       # backend/input
OUTPUT_DIR = GRAPH_DIR     # backend/output

TEMP_DEPARTMENT = "임시학과"


# ======================================================================
# 파일 읽기
# ======================================================================


def load_duties() -> list[dict]:
    duties: dict[str, dict] = {}
    for name in NCS_FILES:
        for r in read_csv(INPUT_DIR / name):
            code = r["세분류코드"].strip()
            if code and code not in duties:
                duties[code] = {
                    "code": code,
                    "name": r["세분류명"].strip(),
                    "major": r["대분류"].strip() or None,
                    "middle": r["중분류"].strip() or None,
                    "minor": r["소분류"].strip() or None,
                }
    return list(duties.values())




def load_groups() -> tuple[list[dict], list[dict]]:
    """(트랙·교양·외부 묶음, 과목→묶음 엣지)"""
    return read_course_groups(OUTPUT_DIR / "nodes", OUTPUT_DIR / "edges")


def to_credit(value) -> int | None:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 9 else None


def load_courses() -> list[dict]:
    return [
        {
            "code": r["course_code"].strip(),
            "name": r["name"].strip(),
            "credits": to_credit(r.get("credit")),
            "description": (r.get("overview") or "").strip() or None,
        }
        for r in read_rows(OUTPUT_DIR / "nodes" / "course")
        if r.get("course_code")
    ]


def to_year(value) -> int | None:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 4 else None


# ----------------------------------------------------------------------
# 교육과정 적용 연도 (curriculum_courses.curriculum_year) — 연도를 코드에 박지 않음
#   1. backend/.env의 CURRICULUM_YEAR가 있으면 그 값 (직접 정할 때)
#   2. 없으면 데이터의 개설 학기(course_track의 semester, 예: 20261 → 2026)에서 가장 최근 연도
#   3. 데이터에도 없으면 올해
#   → 2027년 데이터(20271, 20272)로 그래프를 다시 만들면 자동으로 2027로 저장됨
# ----------------------------------------------------------------------
def load_curriculum_year() -> int:
    from datetime import date

    from app.helpers.env import load_env_value

    value = (load_env_value("CURRICULUM_YEAR") or "").strip()
    if value.isdigit():
        return int(value)
    years = {
        int(str(r.get("semester"))[:4])
        for r in load_groups()[1]
        if str(r.get("semester") or "")[:4].isdigit()
    }
    return max(years) if years else date.today().year


def load_semesters() -> dict[str, int]:
    """과목 → semester_no 1~8 (학년 target_year + 개설 학기, 학년 없는 과목은 뺌)"""
    years = {
        r["course_code"].strip(): to_year(r.get("target_year"))
        for r in read_rows(OUTPUT_DIR / "nodes" / "course")
        if r.get("course_code")
    }
    terms: dict[str, int] = {}
    for r in load_groups()[1]:
        term = str(r.get("semester") or "")[-1:]
        if term not in ("1", "2"):
            continue
        code = r["src"].strip()
        terms[code] = min(terms.get(code, 9), int(term))
    return {
        code: (years[code] - 1) * 2 + term
        for code, term in terms.items()
        if years.get(code) is not None
    }


# 그래프 이수구분 → DB course_tracks.category (스키마에 전공기초가 없어서 전기는 전공선택)
CATEGORY_OF_ISU = {
    "전필": "전공필수", "교필": "교양필수",
    "전선": "전공선택", "전기": "전공선택", "MD전선": "전공선택", "복전선": "전공선택",
    "선필교": "교양선택", "일교": "교양선택",
}
CATEGORY_ORDER = ["전공필수", "교양필수", "전공선택", "교양선택", "일반선택"]   # 앞일수록 우선


def load_course_tracks() -> list[tuple[str, str, str]]:
    """[(과목 코드, 트랙 이름, category)] (같은 과목·트랙은 우선순위 높은 category 하나)"""
    groups, memberships = load_groups()
    track_names = {g["code"]: g["name"].strip() for g in groups if g["code"] and g["name"]}
    best: dict[tuple[str, str], str] = {}
    for r in memberships:
        name = track_names.get(r.get("dst"))
        if not name:
            continue
        key = (r["src"].strip(), name)
        category = CATEGORY_OF_ISU.get(r.get("isu_type") or "", "일반선택")
        if key not in best or CATEGORY_ORDER.index(category) < CATEGORY_ORDER.index(best[key]):
            best[key] = category
    return [(code, name, category) for (code, name), category in best.items()]


# ======================================================================
# DB에 넣기
# ======================================================================
def seed(conn, summarizer=None) -> None:
    duties = load_duties()
    conn.execute(
        text(
            "INSERT INTO ncs_duties (code, name, major_name, middle_name, minor_name) "
            "VALUES (:code, :name, :major, :middle, :minor) "
            "ON DUPLICATE KEY UPDATE name = VALUES(name)"
        ),
        duties,
    )
    logger.info("ncs_duties: %d개", len(duties))

    courses = load_courses()
    if summarizer is not None:
        courses = summarizer.apply(courses)
    conn.execute(
        text(
            "INSERT INTO courses (code, name, credits, description) "
            "VALUES (:code, :name, :credits, :description) "
            "ON DUPLICATE KEY UPDATE name = VALUES(name), credits = VALUES(credits), "
            "description = VALUES(description)"
        ),
        courses,
    )
    logger.info("courses: %d개", len(courses))

    conn.execute(text("INSERT IGNORE INTO departments (name) VALUES (:name)"), {"name": TEMP_DEPARTMENT})
    dept_id = conn.execute(text("SELECT id FROM departments WHERE name = :name"), {"name": TEMP_DEPARTMENT}).scalar_one()

    track_names = sorted({g["name"].strip() for g in load_groups()[0] if g["name"]})
    conn.execute(
        text("INSERT INTO tracks (department_id, name, kind) VALUES (:dept, :name, :kind) "
             "ON DUPLICATE KEY UPDATE kind = VALUES(kind)"),          # kind: 트랙 / 학과 / 기타 (트랙 세트 추천에 씀)
        [{"dept": dept_id, "name": n, "kind": track_kind(n)} for n in track_names],
    )
    logger.info("tracks: %d개", len(track_names))

    course_ids = {r.code: r.id for r in conn.execute(text("SELECT code, id FROM courses"))}
    track_ids = {
        r.name: r.id
        for r in conn.execute(text("SELECT name, id FROM tracks WHERE department_id = :dept"), {"dept": dept_id})
    }
    course_tracks = [
        {"course": course_ids[code], "track": track_ids[name], "category": category}
        for code, name, category in load_course_tracks()
        if code in course_ids and name in track_ids
    ]
    conn.execute(
        text(
            "INSERT INTO course_tracks (course_id, track_id, category) VALUES (:course, :track, :category) "
            "ON DUPLICATE KEY UPDATE category = VALUES(category)"
        ),
        course_tracks,
    )
    logger.info("course_tracks: %d개 (필수 %d개)", len(course_tracks),
                sum(1 for r in course_tracks if r["category"] in ("전공필수", "교양필수")))

    year = load_curriculum_year()
    conn.execute(
        text("DELETE FROM curriculum_courses WHERE department_id = :dept AND curriculum_year = :year"),
        {"dept": dept_id, "year": year},
    )   # 예전 임시 학기(1-1, 1-2)가 남지 않게 지우고 새로 넣음
    rows = [
        {"dept": dept_id, "year": year, "course": course_ids[code], "sem": sem}
        for code, sem in load_semesters().items()
        if code in course_ids
    ]
    conn.execute(
        text(
            "INSERT INTO curriculum_courses (department_id, curriculum_year, course_id, semester_no) "
            "VALUES (:dept, :year, :course, :sem) "
            "ON DUPLICATE KEY UPDATE semester_no = VALUES(semester_no)"
        ),
        rows,
    )
    logger.info("curriculum_courses: %d개 (학년 없는 과목 %d개는 뺌)", len(rows), len(course_ids) - len(rows))
    logger.info("course_prerequisites: %d개", _save_prerequisites(conn, load_prerequisites()))


# ======================================================================
# BaseDataWriter: 필요한 것만 넣기
#   - 파일은 처음 한 번만 읽어서 코드별로 찾아 둠
#   - 이미 넣은 코드는 다시 안 넣음 (같은 실행 안에서)
#   - 같은 code가 DB에 이미 있으면 이름만 갱신 (ON DUPLICATE KEY UPDATE, INSERT IGNORE)
# ======================================================================
class BaseDataWriter:
    def __init__(self, engine=None, summarizer=None):
        self._engine = engine
        self._summarizer = summarizer        # CourseSummarizer (없으면 원래 설명 그대로)
        self._duties: dict[str, dict] | None = None
        self._courses: dict[str, dict] = {}
        self._course_tracks: dict[str, list[tuple[str, str]]] = {}   # 과목 → [(트랙 이름, category)]
        self._semesters: dict[str, int] = {}                         # 과목 → semester_no 1~8 (학년 없는 과목은 없음)
        self._prereqs: dict[str, set[str]] = {}                      # 과목 → 선수 과목 code
        self._year = 0                                               # 교육과정 적용 연도 (load_curriculum_year)
        self._done_duties: set[str] = set()
        self._done_courses: set[str] = set()
        self._done_tracks: set[str] = set()

    def _load(self) -> None:
        if self._duties is not None:
            return
        self._duties = {d["code"]: d for d in load_duties()}
        self._courses = {c["code"]: c for c in load_courses()}
        for code, track, category in load_course_tracks():
            self._course_tracks.setdefault(code, []).append((track, category))
        self._semesters = load_semesters()
        self._prereqs = load_prerequisites()
        self._year = load_curriculum_year()
        if self._engine is None:
            self._engine = create_db_engine()

    def ensure(self, duty_codes=(), course_codes=(), track_names=()) -> None:
        """직무·과목·트랙 중 아직 안 넣은 것만 DB에 넣음 (파일에 없는 코드는 건너뜀)"""
        self._load()
        duties = [self._duties[c] for c in dict.fromkeys(duty_codes) if c not in self._done_duties and c in self._duties]
        courses = [self._courses[c] for c in dict.fromkeys(course_codes) if c not in self._done_courses and c in self._courses]
        memberships = [(c["code"], t, cat) for c in courses for t, cat in self._course_tracks.get(c["code"], [])]
        tracks = [t for t in dict.fromkeys([*track_names, *(t for _, t, _ in memberships)]) if t not in self._done_tracks]
        if not (duties or courses or tracks):
            return
        if courses and self._summarizer is not None:
            courses = self._summarize(courses)

        with self._engine.begin() as conn:
            if duties:
                conn.execute(
                    text(
                        "INSERT INTO ncs_duties (code, name, major_name, middle_name, minor_name) "
                        "VALUES (:code, :name, :major, :middle, :minor) "
                        "ON DUPLICATE KEY UPDATE name = VALUES(name)"
                    ),
                    duties,
                )
            if courses:
                conn.execute(
                    text(
                        "INSERT INTO courses (code, name, credits, description) "
                        "VALUES (:code, :name, :credits, :description) "
                        "ON DUPLICATE KEY UPDATE name = VALUES(name), credits = VALUES(credits), "
                        "description = VALUES(description)"
                    ),
                    courses,
                )
            if tracks or memberships or courses:
                conn.execute(text("INSERT IGNORE INTO departments (name) VALUES (:name)"), {"name": TEMP_DEPARTMENT})
                dept_id = conn.execute(
                    text("SELECT id FROM departments WHERE name = :name"), {"name": TEMP_DEPARTMENT}
                ).scalar_one()
            if tracks:
                conn.execute(
                    text("INSERT INTO tracks (department_id, name, kind) VALUES (:dept, :name, :kind) "
                         "ON DUPLICATE KEY UPDATE kind = VALUES(kind)"),
                    [{"dept": dept_id, "name": n, "kind": track_kind(n)} for n in tracks],
                )
            if memberships:
                course_ids = {
                    r.code: r.id for r in conn.execute(
                        text("SELECT code, id FROM courses WHERE code IN :codes").bindparams(
                            bindparam("codes", expanding=True)),
                        {"codes": [c["code"] for c in courses]},
                    )
                }
                track_ids = {
                    r.name: r.id for r in conn.execute(
                        text("SELECT name, id FROM tracks WHERE department_id = :dept"), {"dept": dept_id}
                    )
                }
                rows = [
                    {"course": course_ids[c], "track": track_ids[t], "category": cat}
                    for c, t, cat in memberships if c in course_ids and t in track_ids
                ]
                if rows:
                    conn.execute(
                        text(
                            "INSERT INTO course_tracks (course_id, track_id, category) "
                            "VALUES (:course, :track, :category) "
                            "ON DUPLICATE KEY UPDATE category = VALUES(category)"
                        ),
                        rows,
                    )

            if courses:
                _save_curriculum(conn, dept_id, {c["code"]: self._semesters[c["code"]]
                                                 for c in courses if c["code"] in self._semesters}, self._year)
                _save_prerequisites(conn, self._prereqs)

        self._done_duties.update(d["code"] for d in duties)
        self._done_courses.update(c["code"] for c in courses)
        self._done_tracks.update(tracks)
        logger.info("    [기본 데이터] 직무 %d, 과목 %d, 트랙 %d개를 DB에 넣음", len(duties), len(courses), len(tracks))


    def _summarize(self, courses: list[dict]) -> list[dict]:
        """DB에 이미 요약된 설명이 있으면 그대로 쓰고, 없는 과목만 요약기로 보냄"""
        with self._engine.connect() as conn:
            saved = {
                r.code: r.description
                for r in conn.execute(
                    text("SELECT code, description FROM courses WHERE code IN :codes").bindparams(
                        bindparam("codes", expanding=True)),
                    {"codes": [c["code"] for c in courses]},
                )
                if self._summarizer.is_short(r.description)
            }
        need = [c for c in courses if c["code"] not in saved]
        done = {c["code"]: c for c in self._summarizer.apply(need)} if need else {}
        logger.info("    [과목 요약] DB에 저장된 요약 사용 %d개, 요약기로 보냄 %d개", len(saved), len(need))
        return [{**c, "description": saved[c["code"]]} if c["code"] in saved else done[c["code"]] for c in courses]


# ----------------------------------------------------------------------
# 과목 권장 학기 저장 (curriculum_courses, 임시학과 · year 기준)
#   - semesters: {과목 code: semester_no}, DB에 없는 과목 code는 건너뜀
#   - year: 교육과정 적용 연도 (load_curriculum_year)
# ----------------------------------------------------------------------
def _save_curriculum(conn, dept_id: int, semesters: dict[str, int], year: int) -> int:
    if not semesters:
        return 0
    course_ids = {
        r.code: r.id for r in conn.execute(
            text("SELECT code, id FROM courses WHERE code IN :codes").bindparams(bindparam("codes", expanding=True)),
            {"codes": list(semesters)},
        )
    }
    rows = [{"dept": dept_id, "year": year, "course": course_ids[c], "sem": s}
            for c, s in semesters.items() if c in course_ids]
    if rows:
        conn.execute(
            text(
                "INSERT INTO curriculum_courses (department_id, curriculum_year, course_id, semester_no) "
                "VALUES (:dept, :year, :course, :sem) "
                "ON DUPLICATE KEY UPDATE semester_no = VALUES(semester_no)"
            ),
            rows,
        )
    return len(rows)


# ----------------------------------------------------------------------
# 선수 과목 저장 (course_prerequisites)
#   - prereqs: {과목 code: {선수 과목 code}}, 두 과목이 모두 DB에 있는 것만 넣음
# ----------------------------------------------------------------------
def _save_prerequisites(conn, prereqs: dict[str, set[str]]) -> int:
    codes = set(prereqs) | {p for ps in prereqs.values() for p in ps}
    if not codes:
        return 0
    ids = {
        r.code: r.id for r in conn.execute(
            text("SELECT code, id FROM courses WHERE code IN :codes").bindparams(bindparam("codes", expanding=True)),
            {"codes": list(codes)},
        )
    }
    rows = [{"course": ids[c], "prereq": ids[p]} for c, ps in prereqs.items() for p in ps if c in ids and p in ids and c != p]
    if rows:
        conn.execute(
            text("INSERT IGNORE INTO course_prerequisites (course_id, prereq_course_id) VALUES (:course, :prereq)"),
            rows,
        )
    return len(rows)


def load_prerequisites() -> dict[str, set[str]]:
    """과목 → 선수 과목 code (그래프 과목 파일의 선수 과목 글을 과목 이름과 맞춘 결과, track_catalog와 같은 규칙)"""
    from app.repositories.track_catalog import load_track_catalog_from
    cat = load_track_catalog_from(OUTPUT_DIR)
    return {code: ps for code in cat.courses if (ps := cat.prerequisites(code))}


def fill_curriculum() -> None:
    """이미 DB에 있는 과목의 권장 학기·선수 과목만 채움 (예전 배치가 안 넣었던 DB 보충용, LLM 호출 없음)"""
    semesters = load_semesters()
    prereqs = load_prerequisites()
    with create_db_engine().begin() as conn:
        conn.execute(text("INSERT IGNORE INTO departments (name) VALUES (:name)"), {"name": TEMP_DEPARTMENT})
        dept_id = conn.execute(text("SELECT id FROM departments WHERE name = :name"), {"name": TEMP_DEPARTMENT}).scalar_one()
        n = _save_curriculum(conn, dept_id, semesters, load_curriculum_year())
        m = _save_prerequisites(conn, prereqs)
    logger.info("[기본 데이터] 권장 학기 %d개, 선수 과목 %d개를 채움 (DB에 있는 과목만)", n, m)


def load_base_data(summarizer=None) -> None:
    """기본 데이터를 한 번에 넣음 (중간에 실패하면 전부 취소)"""
    logger.info("[기본 데이터] 직무·과목·트랙·교육과정을 DB에 넣음")
    with create_db_engine().begin() as conn:
        seed(conn, summarizer)
    logger.info("[기본 데이터] 끝")


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="배치 기본 데이터 적재")
    parser.add_argument("--curriculum", action="store_true", help="DB에 있는 과목의 권장 학기·선수 과목만 채움 (LLM 호출 없음)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.curriculum:
        fill_curriculum()
        return
    from .course_summarizer import CourseSummarizer
    load_base_data(CourseSummarizer())


if __name__ == "__main__":
    main()
