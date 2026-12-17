"""[임시] 기본 데이터 적재 (DB 팀원의 정식 적재 코드가 나오기 전까지 사용)

input·그래프 파일을 읽어서 배치에 필요한 기본 데이터를 DB에 넣음
- jobs              ← input/ncs_job_titles.csv         (직업코드 → code, 직업명 → name)
- ncs_duties        ← input/ncs_clpos_unit.csv,
                      input/ncs_ksa_ability_attitude.csv (세분류코드 → code, 세분류명, 대·중·소분류명)
- courses           ← output/nodes/course.jsonl        (학수번호, 과목명, 학점, 개요)
                      * input에 과목 파일(courses.json)이 없어서 그래프 생성 결과를 씀
- departments       ← 임시 학과 1개 ("임시학과")
- tracks            ← output/nodes/track.jsonl          (트랙 이름, 임시학과 소속) → 배치가 job_tracks에 추천 트랙 저장할 때 씀
- curriculum_courses← output/nodes/course.jsonl의 target_year (학년 1~4)
                    + output/edges/course_track.jsonl의 semester (개설 학기 20261 / 20262)
                      * semester_no = (학년 - 1) × 2 + 학기  (예: 3학년 1학기 → 5 = 3-1)
                      * 두 학기 다 열리면 1학기 기준
                      * 학년이 없는 과목(대부분 교양)은 학기를 몰라서 넣지 않음

여러 번 실행해도 됨 (같은 code는 이름만 갱신, 새 것만 추가)
실행: backend 폴더에서
    python -m tests.seed_base_data
"""
import csv
import json
import logging
from pathlib import Path

from sqlalchemy import text

from app.repositories.roadmap_repository import create_db_engine

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[1]
INPUT_DIR = BACKEND_DIR / "input"
OUTPUT_DIR = BACKEND_DIR / "output"

TEMP_DEPARTMENT = "임시학과"
CURRICULUM_YEAR = 2026


# ======================================================================
# 파일 읽기
# ======================================================================
def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_jobs() -> list[dict]:
    rows = read_csv(INPUT_DIR / "ncs_job_titles.csv")
    return [
        {"code": r["직업코드"].strip(), "name": r["직업명"].strip(), "ord": i}
        for i, r in enumerate(rows)
        if r["직업코드"].strip()
    ]


def load_duties() -> list[dict]:
    duties: dict[str, dict] = {}
    for name in ("ncs_clpos_unit.csv", "ncs_ksa_ability_attitude.csv"):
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
        for r in read_jsonl(OUTPUT_DIR / "nodes" / "course.jsonl")
        if r.get("course_code")
    ]


def to_year(value) -> int | None:
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 4 else None


def load_semesters() -> dict[str, int]:
    """과목 → semester_no 1~8 (학년 target_year + 개설 학기, 학년 없는 과목은 뺌)"""
    years = {
        r["course_code"].strip(): to_year(r.get("target_year"))
        for r in read_jsonl(OUTPUT_DIR / "nodes" / "course.jsonl")
        if r.get("course_code")
    }
    terms: dict[str, int] = {}
    for r in read_jsonl(OUTPUT_DIR / "edges" / "course_track.jsonl"):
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


# ======================================================================
# DB에 넣기
# ======================================================================
def seed(conn) -> None:
    jobs = load_jobs()
    conn.execute(
        text(
            "INSERT INTO jobs (code, name, sort_order) VALUES (:code, :name, :ord) "
            "ON DUPLICATE KEY UPDATE name = VALUES(name)"
        ),
        jobs,
    )
    logger.info("jobs: %d개", len(jobs))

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
    conn.execute(
        text(
            "INSERT INTO courses (code, name, credits, description) "
            "VALUES (:code, :name, :credits, :description) "
            "ON DUPLICATE KEY UPDATE name = VALUES(name)"
        ),
        courses,
    )
    logger.info("courses: %d개", len(courses))

    conn.execute(text("INSERT IGNORE INTO departments (name) VALUES (:name)"), {"name": TEMP_DEPARTMENT})
    dept_id = conn.execute(text("SELECT id FROM departments WHERE name = :name"), {"name": TEMP_DEPARTMENT}).scalar_one()

    track_names = sorted({r["name"].strip() for r in read_jsonl(OUTPUT_DIR / "nodes" / "track.jsonl") if r.get("name")})
    conn.execute(
        text("INSERT IGNORE INTO tracks (department_id, name) VALUES (:dept, :name)"),
        [{"dept": dept_id, "name": n} for n in track_names],
    )
    logger.info("tracks: %d개", len(track_names))

    conn.execute(
        text("DELETE FROM curriculum_courses WHERE department_id = :dept AND curriculum_year = :year"),
        {"dept": dept_id, "year": CURRICULUM_YEAR},
    )   # 예전 임시 학기(1-1, 1-2)가 남지 않게 지우고 새로 넣음
    course_ids = {r.code: r.id for r in conn.execute(text("SELECT code, id FROM courses"))}
    rows = [
        {"dept": dept_id, "year": CURRICULUM_YEAR, "course": course_ids[code], "sem": sem}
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


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with create_db_engine().begin() as conn:
        seed(conn)
    logger.info("기본 데이터 적재 끝")


if __name__ == "__main__":
    main()
