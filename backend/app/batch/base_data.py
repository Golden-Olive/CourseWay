"""기본 데이터 보충 (팀원 적재 명령 다음에 실행)

기준 데이터는 팀원 적재 명령이 원천 파일에서 바로 넣음 (먼저 실행해야 함)
- python -m app.track_import   → departments(학부), tracks(트랙 코드·kind)        ← input/hansung_depts_tracks.csv
- python -m app.course_import  → courses(과목·학점·원문 개요), course_tracks(이수구분), course_sections ← input/courses.json
- python -m app.duty_import    → ncs_duties(직무)                                    ← input/ncs_clpos_unit.csv, ncs_ksa_ability_attitude.csv

여기서는 그 위에 원천 파일에 없는 것만 보충함 (그래프 결과 output/ 기준, .parquet 우선, 없으면 .jsonl)
- courses.description   : 과목 개요를 짧게 요약해서 바꿈 (course_summarizer.py, LLM, 캐시 → 한 번 요약한 과목은 다시 안 함)
                          * course_import는 원문 개요를 넣고, 이미 값이 있으면 덮지 않음 → 요약이 유지됨
- curriculum_courses    : 권장 학기 = (학년 target_year - 1) × 2 + 개설 학기 (예: 3학년 1학기 → 5 = 3-1)
                          * 과목이 속한 트랙의 학부(course_tracks → tracks.department_id)마다 한 줄 (검색의 트랙 카드가 학부로 찾음)
                          * 두 학기 다 열리면 1학기 기준, 학년이 없는 과목(대부분 교양)은 넣지 않음
                          * 적용 연도는 load_curriculum_year (하드코딩 없음)
- course_prerequisites  : 선수 과목 글을 과목 이름과 맞춘 결과 (두 과목이 모두 DB에 있을 때만)

1. load_base_data (전체, data_pipeline의 base 단계): DB의 과목 전부
2. BaseDataWriter (상상로드 서비스가 씀): 저장 직전에 이번 결과가 가리키는 과목만 위 3가지를 채움
   - 직무·과목·트랙이 DB에 없으면 넣지 않고 경고만 함 (팀원 적재 명령을 먼저 돌려야 함)

여러 번 실행해도 됨
실행: backend 폴더에서
    python -m app.batch.base_data                # 전체 보충 (요약·권장 학기·선수 과목)
    python -m app.batch.base_data --curriculum   # 권장 학기·선수 과목만 (LLM 호출 없음)
"""
import logging

from sqlalchemy import bindparam, text

from app.helpers.config import DATA_DIR, GRAPH_DIR
from app.repositories.graph_files import read_course_groups, read_rows
from app.repositories.roadmap_repository import create_db_engine

logger = logging.getLogger(__name__)

INPUT_DIR = DATA_DIR       # backend/input
OUTPUT_DIR = GRAPH_DIR     # backend/output

IMPORT_HINT = "먼저 python -m app.track_import → app.course_import → app.duty_import 를 실행하세요"


# ======================================================================
# 파일 읽기 (그래프 결과)
# ======================================================================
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
    """그래프 과목 파일 → [{code, name, credits, description(원문 개요)}] (요약 원문, 빈 학기 채우기 후보)"""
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


def load_prerequisites() -> dict[str, set[str]]:
    """과목 → 선수 과목 code (그래프 과목 파일의 선수 과목 글을 과목 이름과 맞춘 결과, track_catalog와 같은 규칙)"""
    from app.repositories.track_catalog import load_track_catalog_from
    cat = load_track_catalog_from(OUTPUT_DIR)
    return {code: ps for code in cat.courses if (ps := cat.prerequisites(code))}


# 그래프 이수구분 → DB course_tracks.category (스키마에 전공기초가 없어서 전기는 전공선택)
#   * course_import(팀원)가 이 규칙을 그대로 가져다 씀 → 규칙은 여기 한 곳에만
CATEGORY_OF_ISU = {
    "전필": "전공필수", "교필": "교양필수",
    "전선": "전공선택", "전기": "전공선택", "MD전선": "전공선택", "복전선": "전공선택",
    "선필교": "교양선택", "일교": "교양선택",
}
CATEGORY_ORDER = ["전공필수", "교양필수", "전공선택", "교양선택", "일반선택"]   # 앞일수록 우선


# ======================================================================
# DB 보충 (공통 함수)
# ======================================================================
def _expanding(sql: str):
    return text(sql).bindparams(bindparam("codes", expanding=True))


def _course_ids(conn, codes) -> dict[str, int]:
    codes = list(dict.fromkeys(codes))
    if not codes:
        return {}
    return {r.code: r.id for r in conn.execute(_expanding("SELECT code, id FROM courses WHERE code IN :codes"),
                                               {"codes": codes})}


def _save_descriptions(conn, courses: list[dict]) -> int:
    """요약한 설명으로 바꿈 (DB에 있는 과목만)"""
    rows = [{"code": c["code"], "description": c["description"]} for c in courses if c.get("description")]
    if rows:
        conn.execute(text("UPDATE courses SET description = :description WHERE code = :code"), rows)
    return len(rows)


# ----------------------------------------------------------------------
# 권장 학기 저장 (curriculum_courses)
#   - semesters: {과목 code: semester_no}, DB에 없는 과목·트랙에 안 들어간 과목은 건너뜀
#   - 과목이 속한 트랙의 학부마다 한 줄 (같은 학기)
#   - replace=True면 그 연도의 기존 줄을 지우고 새로 넣음 (전체 보충)
# ----------------------------------------------------------------------
def _save_curriculum(conn, semesters: dict[str, int], year: int, replace: bool = False) -> int:
    if not semesters:
        return 0
    depts: dict[str, set[int]] = {}
    for r in conn.execute(_expanding(
        "SELECT DISTINCT c.code, c.id, t.department_id FROM course_tracks ct "
        "JOIN courses c ON c.id = ct.course_id JOIN tracks t ON t.id = ct.track_id WHERE c.code IN :codes"
    ), {"codes": list(semesters)}):
        depts.setdefault((r.code, r.id), set()).add(r.department_id)
    rows = [{"dept": d, "year": year, "course": cid, "sem": semesters[code]}
            for (code, cid), ds in depts.items() for d in ds]
    if replace:
        conn.execute(text("DELETE FROM curriculum_courses WHERE curriculum_year = :year"), {"year": year})
    if rows:
        conn.execute(text(
            "INSERT INTO curriculum_courses (department_id, curriculum_year, course_id, semester_no) "
            "VALUES (:dept, :year, :course, :sem) ON DUPLICATE KEY UPDATE semester_no = VALUES(semester_no)"
        ), rows)
    return len(rows)


# ----------------------------------------------------------------------
# 선수 과목 저장 (course_prerequisites)
#   - prereqs: {과목 code: {선수 과목 code}}, 두 과목이 모두 DB에 있는 것만 넣음
# ----------------------------------------------------------------------
def _save_prerequisites(conn, prereqs: dict[str, set[str]]) -> int:
    ids = _course_ids(conn, set(prereqs) | {p for ps in prereqs.values() for p in ps})
    rows = [{"course": ids[c], "prereq": ids[p]} for c, ps in prereqs.items() for p in ps if c in ids and p in ids and c != p]
    if rows:
        conn.execute(
            text("INSERT IGNORE INTO course_prerequisites (course_id, prereq_course_id) VALUES (:course, :prereq)"),
            rows,
        )
    return len(rows)


def _check_imported(conn) -> None:
    """팀원 적재(트랙·과목)가 됐는지 (안 됐으면 보충할 대상이 없음)"""
    counts = {t: conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one() for t in ("tracks", "courses", "course_tracks")}
    empty = [t for t, n in counts.items() if n == 0]
    if empty:
        raise RuntimeError(f"DB에 {', '.join(empty)}가 비어 있습니다. {IMPORT_HINT}")


# ======================================================================
# 1. 전체 보충
# ======================================================================
def seed(conn, summarizer=None) -> None:
    _check_imported(conn)
    graph_courses = load_courses()
    in_db = set(_course_ids(conn, [c["code"] for c in graph_courses]))
    courses = [c for c in graph_courses if c["code"] in in_db and c.get("description")]
    if summarizer is not None:
        logger.info("courses.description 요약: %d개", _save_descriptions(conn, summarizer.apply(courses)))
    year = load_curriculum_year()
    n = _save_curriculum(conn, load_semesters(), year, replace=True)
    logger.info("curriculum_courses: %d줄 (%d년, 과목 × 그 과목 트랙의 학부)", n, year)
    logger.info("course_prerequisites: %d개", _save_prerequisites(conn, load_prerequisites()))


def fill_curriculum() -> None:
    """권장 학기·선수 과목만 채움 (LLM 호출 없음)"""
    with create_db_engine().begin() as conn:
        _check_imported(conn)
        n = _save_curriculum(conn, load_semesters(), load_curriculum_year(), replace=True)
        m = _save_prerequisites(conn, load_prerequisites())
    logger.info("[기본 데이터] 권장 학기 %d줄, 선수 과목 %d개를 채움 (DB에 있는 과목만)", n, m)


def load_base_data(summarizer=None) -> None:
    """전체 보충 (중간에 실패하면 전부 취소)"""
    logger.info("[기본 데이터] 과목 요약·권장 학기·선수 과목 보충 (기준 데이터는 팀원 적재 명령)")
    with create_db_engine().begin() as conn:
        seed(conn, summarizer)
    logger.info("[기본 데이터] 끝")


# ======================================================================
# 2. BaseDataWriter: 저장 직전에 필요한 과목만 보충
#   - 파일은 처음 한 번만 읽어서 코드별로 찾아 둠
#   - 이미 한 코드는 다시 안 함 (같은 실행 안에서)
#   - 직무·과목·트랙이 DB에 없으면 경고만 (넣지 않음, 이어지는 저장에서 그 행은 빠짐)
# ======================================================================
class BaseDataWriter:
    def __init__(self, engine=None, summarizer=None):
        self._engine = engine
        self._summarizer = summarizer        # CourseSummarizer (없으면 설명은 그대로)
        self._courses: dict[str, dict] | None = None   # 과목 code → 그래프 과목 (요약 원문)
        self._semesters: dict[str, int] = {}           # 과목 → semester_no 1~8 (학년 없는 과목은 없음)
        self._prereqs: dict[str, set[str]] = {}        # 과목 → 선수 과목 code
        self._year = 0                                 # 교육과정 적용 연도 (load_curriculum_year)
        self._done_duties: set[str] = set()
        self._done_courses: set[str] = set()
        self._done_tracks: set[str] = set()

    def _load(self) -> None:
        if self._courses is not None:
            return
        self._courses = {c["code"]: c for c in load_courses()}
        self._semesters = load_semesters()
        self._prereqs = load_prerequisites()
        self._year = load_curriculum_year()
        if self._engine is None:
            self._engine = create_db_engine()

    def ensure(self, duty_codes=(), course_codes=(), track_names=()) -> None:
        """아직 안 한 것만: DB에 있는지 확인 + 과목 요약·권장 학기·선수 과목 보충"""
        self._load()
        duties = [c for c in dict.fromkeys(duty_codes) if c not in self._done_duties]
        codes = [c for c in dict.fromkeys(course_codes) if c not in self._done_courses]
        tracks = [t for t in dict.fromkeys(track_names) if t not in self._done_tracks]
        if not (duties or codes or tracks):
            return

        with self._engine.begin() as conn:
            self._warn_missing(conn, duties, codes, tracks)
            in_db = set(_course_ids(conn, codes))
            courses = [self._courses[c] for c in codes if c in in_db and c in self._courses]
            if courses and self._summarizer is not None:
                _save_descriptions(conn, self._summarize(conn, courses))
            if in_db:
                _save_curriculum(conn, {c: self._semesters[c] for c in in_db if c in self._semesters}, self._year)
                _save_prerequisites(conn, {c: self._prereqs[c] for c in in_db if c in self._prereqs})

        self._done_duties.update(duties)
        self._done_courses.update(codes)
        self._done_tracks.update(tracks)
        logger.info("    [기본 데이터] 과목 %d개 보충 (요약·권장 학기·선수 과목), 직무 %d·트랙 %d개 확인",
                    len(in_db), len(duties), len(tracks))

    @staticmethod
    def _warn_missing(conn, duties: list[str], codes: list[str], tracks: list[str]) -> None:
        checks = [("ncs_duties", "code", duties, "직무"), ("courses", "code", codes, "과목"), ("tracks", "name", tracks, "트랙")]
        for table, column, values, label in checks:
            if not values:
                continue
            found = {r[0] for r in conn.execute(_expanding(f"SELECT {column} FROM {table} WHERE {column} IN :codes"),
                                                {"codes": values})}
            missing = [v for v in values if v not in found]
            if missing:
                logger.warning("    [기본 데이터] DB에 없는 %s %d개 %s → 저장에서 빠짐. %s",
                               label, len(missing), missing[:5], IMPORT_HINT)

    def _summarize(self, conn, courses: list[dict]) -> list[dict]:
        """DB에 이미 요약된 설명이 있으면 그대로 쓰고, 없는 과목만 요약기로 보냄"""
        saved = {
            r.code: r.description
            for r in conn.execute(_expanding("SELECT code, description FROM courses WHERE code IN :codes"),
                                  {"codes": [c["code"] for c in courses]})
            if self._summarizer.is_short(r.description)
        }
        need = [c for c in courses if c["code"] not in saved and c.get("description")]
        done = self._summarizer.apply(need) if need else []
        logger.info("    [과목 요약] DB에 저장된 요약 사용 %d개, 요약기로 보냄 %d개", len(saved), len(need))
        return done


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="기본 데이터 보충 (과목 요약·권장 학기·선수 과목), 팀원 적재 명령 다음에 실행")
    parser.add_argument("--curriculum", action="store_true", help="권장 학기·선수 과목만 채움 (LLM 호출 없음)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.curriculum:
        fill_curriculum()
        return
    from .course_summarizer import CourseSummarizer
    load_base_data(CourseSummarizer())


if __name__ == "__main__":
    main()
