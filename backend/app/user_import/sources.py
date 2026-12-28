"""두 JSON 파일을 StudentRecord 목록으로 바꾼다.

- students_fake.json: 학생 기본 정보, 학기별 수강 과목, 자격증, 비교과 이수 이력
- job_analysis_fake.json: 학생별 직무 역량, 공통 역량, 추천 기업
  · profile의 이름·전공, owned_certificates는 students 쪽 값과 같아야 함 (DB에는 한 번만 저장)
- 졸업요건 현황(graduation_requirements)은 이수 과목에서 계산되는 값이라 저장하지 않음
"""
import json
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from app.graph.io_utils import iter_csv
from app.helpers.config import HSPORTAL_PROGRAMS_CSV, JOB_ANALYSIS_JSON, STUDENTS_JSON

from .records import (
    CertificateRecord, CommonCompetencyRecord, CompanyMatchRecord, CompanyRecord, CompetencyRecord,
    JobAnalysisRecord, MajorRecord, ProgramRecord, RecommendedCourseRecord, StudentRecord, TakenCourseRecord,
)

IN_PROGRESS = "수강 중"


def semester_no(year: int, semester: int) -> int:
    if not (1 <= year <= 4 and semester in (1, 2)):
        raise ValueError(f"학기 범위 밖: {year}-{semester}")
    return (year - 1) * 2 + semester


def parse_semester_label(label: str) -> int:
    """"3-1" → 5"""
    try:
        year, sem = (int(x) for x in label.split("-"))
    except (ValueError, AttributeError):
        raise ValueError(f"학기 표기가 'Y-S' 형식이 아님: {label!r}")
    return semester_no(year, sem)


def completed_semesters(ct: dict) -> int:
    """completed_through → 이수를 마친 학기 수. 수강 중이면 그 학기는 빼고 셈. 값이 없으면 0"""
    year, sem = ct.get("year"), ct.get("semester")
    if not year or not sem:
        return 0
    n = semester_no(year, sem)
    return n - 1 if ct.get("in_progress") else n


def admission_year(student_id: str) -> int | None:
    """가상 학번 규칙 가정: 앞 2자리 = 입학연도 끝 2자리 (2471256 → 2024)"""
    return 2000 + int(student_id[:2]) if len(student_id) >= 2 and student_id[:2].isdigit() else None


def parse_period(period: str | None) -> tuple[date | None, date | None]:
    """"2026-03-02~2026-06-21" → (date, date). 형식이 틀리면 (None, None)"""
    try:
        start, end = (date.fromisoformat(p.strip()) for p in (period or "").split("~"))
        return start, end
    except ValueError:
        return None, None


@lru_cache(maxsize=None)
def _program_catalog(path: Path) -> dict[int, tuple[str, date, date]]:
    """비교과 통합 CSV → {프로그램 id: (제목, 운영 시작일, 운영 종료일)}. 학생 JSON의 programId를 이름·기간으로 풀 때 쓴다"""
    day = lambda v: datetime.strptime(v.strip(), "%Y.%m.%d %H:%M").date()
    return {int(r["id"]): (r["title"].strip(), day(r["run_start"]), day(r["run_end"])) for r in iter_csv(path)}


def _program(p: dict, programs_path: Path) -> ProgramRecord:
    """학생의 비교과 한 건. programId가 있으면 이름·기간은 프로그램 파일에서, 없으면(옛 형식) name/period를 그대로 쓴다"""
    if "programId" not in p:
        return ProgramRecord(name=p["name"], points=int(p.get("points") or 0),
                             period_start=parse_period(p.get("period"))[0], period_end=parse_period(p.get("period"))[1],
                             completed=bool(p.get("completed")))
    pid = int(p["programId"])
    catalog = _program_catalog(programs_path)
    if pid not in catalog:
        raise ValueError(f"programId {pid}가 {programs_path.name}에 없음")
    title, start, end = catalog[pid]
    return ProgramRecord(name=title, points=int(p.get("points") or 0), period_start=start, period_end=end,
                         completed=bool(p.get("completed")), program_id=pid)


class FakeUserJsonSource:
    def __init__(self, students_path: Path = STUDENTS_JSON, job_analysis_path: Path | None = JOB_ANALYSIS_JSON,
                 programs_path: Path = HSPORTAL_PROGRAMS_CSV):
        self.students_path = students_path
        self.programs_path = programs_path
        self.job_analysis_path = job_analysis_path

    def students(self) -> list[StudentRecord]:
        raw_students = _read(self.students_path)["students"]
        analyses = {}
        if self.job_analysis_path is not None:
            for raw in _read(self.job_analysis_path)["students"]:
                sid = str(raw["student_id"])
                if sid in analyses:
                    raise ValueError(f"직무분석 학번 중복: {sid}")
                analyses[sid] = raw

        records, seen = [], set()
        for raw in raw_students:
            sid = str(raw["student_id"])
            try:
                rec = _student(raw, self.programs_path)
                job = analyses.get(sid)
                if job is not None:
                    rec = _attach_job_analysis(rec, job)
            except (KeyError, TypeError, ValueError) as e:
                raise ValueError(f"학생 {sid}: {e}") from e
            records.append(rec)
            seen.add(sid)

        unknown = sorted(set(analyses) - seen)
        if unknown:
            raise ValueError(f"직무분석에만 있고 학생 데이터에 없는 학번: {unknown}")
        return records


def _read(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _student(raw: dict, programs_path: Path = HSPORTAL_PROGRAMS_CSV) -> StudentRecord:
    sid = str(raw["student_id"])
    ct = raw.get("completed_through") or {}
    done = completed_semesters(ct)
    if "completed_semesters" in ct and ct["completed_semesters"] != done:
        raise ValueError(f"completed_semesters {ct['completed_semesters']}가 학기({ct.get('year')}-{ct.get('semester')})와 맞지 않음")

    majors = sorted(raw.get("majors") or [], key=lambda m: m.get("order", 0))
    courses = []
    for sem in raw["semesters"]:
        no = semester_no(sem["year"], sem["semester"])
        for i, c in enumerate(sem["courses"]):
            in_progress = c["status"] == IN_PROGRESS
            courses.append(TakenCourseRecord(
                semester_no=no, sort_order=i, code=c["course_code"], name=c["course_name"], credits=int(c["credits"]),
                category=c.get("category") or None,
                grade=None if in_progress else c.get("grade"),
                grade_point=None if in_progress else c.get("grade_point"),
                in_progress=in_progress,
            ))

    return StudentRecord(
        student_id=sid,
        name=raw["name"],
        college=raw.get("college"),
        enrollment_status=raw.get("enrollment_status"),
        admission_year=admission_year(sid),
        cumulative_gpa=raw.get("cumulative_gpa"),
        completed_semesters=done,
        majors=tuple(MajorRecord(priority=i, kind=m["kind"], code=m["code"], name=m["name"])
                     for i, m in enumerate(majors, start=1)),
        courses=tuple(courses),
        certificates=tuple(CertificateRecord(name=c["name"], issuer=c.get("issuer"), acquired=c.get("acquired"))
                           for c in raw.get("certificates") or []),
        programs=tuple(_program(p, programs_path) for p in raw.get("extracurricular_programs") or []),
    )


def _attach_job_analysis(rec: StudentRecord, raw: dict) -> StudentRecord:
    from dataclasses import replace

    profile = raw["profile"]
    if profile["name"] != rec.name:
        raise ValueError(f"직무분석 이름 {profile['name']!r}이 학생 이름 {rec.name!r}과 다름")
    if list(profile["majors"]) != [m.name for m in rec.majors]:
        raise ValueError(f"직무분석 전공 {profile['majors']}이 학생 전공 {[m.name for m in rec.majors]}과 다름")
    if list(raw.get("owned_certificates") or []) != [c.name for c in rec.certificates]:
        raise ValueError("직무분석 owned_certificates가 학생 자격증 목록과 다름")

    competencies = []
    for c in raw["competencies"]:
        if c["id"] != c["ncs_code"]:
            raise ValueError(f"역량 id {c['id']}와 ncs_code {c['ncs_code']}가 다름")
        row, col = c["grid"]
        competencies.append(CompetencyRecord(ncs_code=c["ncs_code"], name=c["name"], level=int(c["level"]),
                                             grid_row=int(row), grid_col=int(col),
                                             evidence_courses=tuple(c.get("evidence_courses") or [])))

    matches = tuple(
        CompanyMatchRecord(
            company=CompanyRecord(code=c["id"], name=c["name"], industry=c.get("industry"),
                                  website=c.get("website"), description=c.get("description")),
            role=c["role"], pick=bool(c.get("pick")), advice=c.get("advice"),
            certificates=tuple(c.get("certificates") or []),
            next_steps=tuple(c.get("next_steps") or []),
            requirements=tuple((r["id"], int(r["required"])) for r in c.get("requirements") or []),
            recommended_courses=tuple(
                RecommendedCourseRecord(code=r["course_code"], name=r["course_name"],
                                        semester_no=parse_semester_label(r["semester"]))
                for r in c.get("recommended_courses") or []),
        )
        for c in raw["companies"]
    )
    return replace(rec, job_analysis=JobAnalysisRecord(
        status_label=profile["status"],
        summary=profile.get("summary"),
        competencies=tuple(competencies),
        common_competencies=tuple(CommonCompetencyRecord(key=c["id"], name=c["name"], level=int(c["level"]),
                                                         evidence=c.get("evidence") or None)
                                  for c in raw.get("common_competencies") or []),
        matches=matches,
    ))
