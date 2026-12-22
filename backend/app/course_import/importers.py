"""과목 적재. 순서(load → validate → write)는 job_import의 BaseImporter를 따른다.

records 자리에는 목록 대신 CourseCatalog 하나가 오간다(len()은 과목 개수).
"""
import json
from collections import Counter
from dataclasses import asdict

from app.job_import.importers import BaseImporter, _check_max_len, _check_unique
from app.track_import.repositories import TrackRepository

from .records import CourseCatalog
from .repositories import CourseRepository, CourseSectionRepository, CourseTrackRepository

# VARCHAR/CHAR 길이 (db/schema.sql과 같아야 함)
COURSE_MAX = {"code": 20, "name": 100}
SECTION_MAX = {"plan_key": 19, "semester": 5, "section": 5, "name": 100, "credit_type": 20,
               "time_room": 100, "professor": 50, "department": 50}
GRADE_COLUMNS = ("grade_attendance", "grade_midterm", "grade_final",
                 "grade_assignment", "grade_presentation", "grade_attitude")
MAJOR_KINDS = ("트랙", "학과")   # 과목의 개설 학부를 정할 때 보는 트랙 종류 (교양·외부 구분은 제외)


def department_of(track_codes, track_departments) -> int | None:
    """소속 트랙(트랙·학과만)의 학부가 하나뿐이면 그 학부 id, 여러 학부거나 없으면 None(교양 등)."""
    depts = {track_departments[c][0] for c in track_codes
             if c in track_departments and track_departments[c][1] in MAJOR_KINDS}
    return depts.pop() if len(depts) == 1 else None


class CourseImporter(BaseImporter):
    label = "courses"

    def load(self):
        return self.source.catalog()

    def validate(self, c: CourseCatalog):
        if not c.courses:
            raise ValueError("과목 파일에 과목이 없음")
        _check_unique([r.code for r in c.courses], "과목코드")
        _check_unique([r.plan_key for r in c.sections], "강의계획서 키")
        _check_unique([(r.course_code, r.semester, r.section) for r in c.sections], "(과목, 학기, 분반)")
        for attr, limit in COURSE_MAX.items():
            _check_max_len(c.courses, attr, limit, f"과목 {attr}")
        for attr, limit in SECTION_MAX.items():
            _check_max_len(c.sections, attr, limit, f"계획서 {attr}")

        bad = [r.code for r in c.courses if r.credits is not None and r.credits > 9]
        if bad:
            raise ValueError(f"학점이 9를 넘는 과목: {bad[:10]}")
        bad = [r.plan_key for r in c.sections if len(r.plan_key) != 19 or not r.semester.isdigit()]
        if bad:
            raise ValueError(f"강의계획서 키가 19자리(앞 5자리 학기)가 아님: {bad[:10]}")
        bad = [r.plan_key for r in c.sections if any(getattr(r, g) > 100 for g in GRADE_COLUMNS)]
        if bad:
            raise ValueError(f"성적 비율이 100을 넘는 계획서: {bad[:10]}")

    def write(self, conn, c: CourseCatalog):
        tracks = TrackRepository(conn)
        track_ids = tracks.ids_by_code()
        missing = sorted({m.track_code for m in c.memberships} - set(track_ids))
        if missing:
            raise ValueError(f"DB tracks에 없는 트랙 코드: {missing} (python -m app.track_import 를 먼저 실행)")
        track_departments = tracks.departments_by_code()
        codes_of = {}
        for m in c.memberships:
            codes_of.setdefault(m.course_code, []).append(m.track_code)

        courses = CourseRepository(conn)
        courses.upsert_many([
            {"code": r.code, "name": r.name, "credits": r.credits, "description": r.description,
             "department_id": department_of(codes_of.get(r.code, []), track_departments)}
            for r in c.courses])
        course_ids = courses.ids_by_code()

        CourseTrackRepository(conn).upsert_many([
            {"course_id": course_ids[m.course_code], "track_id": track_ids[m.track_code], "category": m.category}
            for m in c.memberships])

        CourseSectionRepository(conn).upsert_many([self._section_row(s, course_ids) for s in c.sections])

    @staticmethod
    def _section_row(s, course_ids) -> dict:
        row = asdict(s)
        row["course_id"] = course_ids[row.pop("course_code")]
        row["outcomes"] = json.dumps(list(s.outcomes), ensure_ascii=False)
        row["weeks"] = json.dumps(list(s.weeks), ensure_ascii=False)
        return row

    def summary(self, c: CourseCatalog):
        semesters = Counter(s.semester for s in c.sections)
        categories = Counter(m.category for m in c.memberships)
        return "\n".join([
            f"  과목 {len(c.courses)}, 소속(course_tracks) {len(c.memberships)}, 계획서(course_sections) {len(c.sections)}",
            f"  계획서 학기: {', '.join(f'{k} {v}' for k, v in sorted(semesters.items()))}",
            f"  이수구분: {', '.join(f'{k} {v}' for k, v in categories.most_common())}",
        ])
