"""학생·직무분석 적재. 순서(load → validate → write)는 job_import의 BaseImporter를 따른다.

쓰는 순서: 코드 → id 맵 읽기 → companies → (학생마다) users → user_tracks → 이수 과목 → 자격증·비교과 → 직무분석
"""
from collections import Counter

from app.auth.passwords import hash_password
from app.helpers.config import DEMO_STUDENT_PASSWORD
from app.job_import.importers import BaseImporter, _check_max_len, _check_unique

from .records import CompanyRecord, StudentRecord
from .repositories import CompanyRepository, JobAnalysisRepository, LookupRepository, UserDetailRepository, UserRepository

# VARCHAR 길이 (db/schema.sql과 같아야 함)
STUDENT_MAX = {"student_id": 30, "name": 50, "college": 50, "enrollment_status": 20}
COMPANY_MAX = {"code": 50, "name": 100, "industry": 100, "website": 255}


class UserImporter(BaseImporter):
    label = "users"

    def __init__(self, source, password: str = DEMO_STUDENT_PASSWORD, reset_password: bool = False):
        """password: 새 사용자의 초기 비밀번호 (해시로만 저장). reset_password면 기존 사용자도 이 비밀번호로 바꿈"""
        super().__init__(source)
        if not password:
            raise ValueError("초기 비밀번호가 비어 있음")
        self.password = password
        self.reset_password = reset_password
        self.stats: Counter = Counter()

    def load(self) -> list[StudentRecord]:
        return self.source.students()

    # ------------------------------------------------------------------
    # 검증 (DB 없이)
    # ------------------------------------------------------------------
    def validate(self, records: list[StudentRecord]):
        if not records:
            raise ValueError("학생 데이터가 없음")
        _check_unique([r.student_id for r in records], "학번")
        for attr, limit in STUDENT_MAX.items():
            _check_max_len(records, attr, limit, f"학생 {attr}")
        for r in records:
            if not 1 <= len(r.majors) <= 2:
                raise ValueError(f"학생 {r.student_id}: 전공은 1~2개여야 함 (지금 {len(r.majors)}개)")
            _check_unique([(c.semester_no, c.code) for c in r.courses], f"학생 {r.student_id}의 학기·과목")
            if r.job_analysis:
                ja = r.job_analysis
                _check_unique([c.ncs_code for c in ja.competencies], f"학생 {r.student_id}의 직무 역량")
                _check_unique([c.key for c in ja.common_competencies], f"학생 {r.student_id}의 공통 역량")
                _check_unique([m.company.code for m in ja.matches], f"학생 {r.student_id}의 추천 기업")
                for c in (*ja.competencies, *ja.common_competencies):
                    if not 0 <= c.level <= 100:
                        raise ValueError(f"학생 {r.student_id}: 역량 수준 {c.level}이 0~100 밖")
        companies = self._companies(records)
        for attr, limit in COMPANY_MAX.items():
            _check_max_len(companies, attr, limit, f"기업 {attr}")

    @staticmethod
    def _companies(records: list[StudentRecord]) -> list[CompanyRecord]:
        """학생들 사이에서 같은 기업 code의 공개 정보가 다르면 오류 (role은 학생마다 달라도 됨)"""
        by_code: dict[str, CompanyRecord] = {}
        for r in records:
            for m in (r.job_analysis.matches if r.job_analysis else ()):
                prev = by_code.setdefault(m.company.code, m.company)
                if prev != m.company:
                    raise ValueError(f"기업 {m.company.code}의 이름·업종·홈페이지·설명이 학생마다 다름")
        return list(by_code.values())

    # ------------------------------------------------------------------
    # 쓰기
    # ------------------------------------------------------------------
    def write(self, conn, records: list[StudentRecord]):
        lookup = LookupRepository(conn)
        tracks = lookup.tracks_by_code()
        missing = sorted({m.code for r in records for m in r.majors} - set(tracks))
        if missing:
            raise ValueError(f"tracks에 없는 전공 코드: {missing} (python -m app.track_import 먼저 실행)")

        course_codes = [c.code for r in records for c in r.courses]
        for r in records:
            if r.job_analysis:
                course_codes += [code for c in r.job_analysis.competencies for code in c.evidence_courses]
                course_codes += [c.code for m in r.job_analysis.matches for c in m.recommended_courses]
        course_ids = lookup.course_ids(course_codes)
        program_ids = lookup.program_ids([p.name for r in records for p in r.programs if p.program_id is None])   # 옛 형식(이름만)
        known_program_ids = lookup.existing_program_ids([p.program_id for r in records for p in r.programs if p.program_id is not None])

        def linked_program(p):
            if p.program_id is not None:
                return p.program_id if p.program_id in known_program_ids else None
            return program_ids.get(p.name)
        company_ids = CompanyRepository(conn).upsert_many([vars(c) for c in self._companies(records)])

        users, details, jobs = UserRepository(conn), UserDetailRepository(conn), JobAnalysisRepository(conn)
        existing = users.existing_login_ids([r.student_id for r in records])
        self.stats = Counter()
        for r in records:
            is_new = r.student_id not in existing
            user_id = users.upsert({
                "login_id": r.student_id, "password_hash": hash_password(self.password), "name": r.name,
                "department_id": tracks[r.majors[0].code][1], "college": r.college,
                "enrollment_status": r.enrollment_status, "admission_year": r.admission_year,
                "cumulative_gpa": r.cumulative_gpa, "completed_semesters": r.completed_semesters,
                "current_semester_no": r.current_semester_no,
            })
            self.stats["new_users" if is_new else "updated_users"] += 1
            if self.reset_password and not is_new:
                users.reset_password(user_id, hash_password(self.password))
                self.stats["password_reset"] += 1

            details.replace_tracks(user_id, [{"user_id": user_id, "track_id": tracks[m.code][0], "priority": m.priority}
                                             for m in r.majors])
            details.replace_courses(user_id, [{
                "user_id": user_id, "course_id": course_ids.get(c.code), "course_code": c.code, "course_name": c.name,
                "credits": c.credits, "category": c.category, "semester_no": c.semester_no,
                "taken_year": r.admission_year + (c.semester_no - 1) // 2 if r.admission_year else None,
                "taken_term": "1" if c.semester_no % 2 else "2",
                "grade": c.grade, "grade_point": c.grade_point, "in_progress": c.in_progress, "sort_order": c.sort_order,
            } for c in r.courses])
            details.replace_certificates(user_id, [{"user_id": user_id, "sort_order": i, "name": c.name, "issuer": c.issuer,
                                                    "acquired_label": c.acquired} for i, c in enumerate(r.certificates)])
            details.replace_programs(user_id, [{
                "user_id": user_id, "sort_order": i, "program_id": linked_program(p), "name": p.name,
                "points": p.points, "period_start": p.period_start, "period_end": p.period_end, "completed": p.completed,
            } for i, p in enumerate(r.programs)])
            self.stats["courses"] += len(r.courses)
            self.stats["courses_unlinked"] += sum(1 for c in r.courses if c.code not in course_ids)
            self.stats["programs_linked"] += sum(1 for p in r.programs if linked_program(p) is not None)

            jobs.delete(user_id)
            if r.job_analysis:
                self._write_job_analysis(jobs, user_id, r, course_ids, company_ids)

    def _write_job_analysis(self, jobs: JobAnalysisRepository, user_id: int, r: StudentRecord,
                            course_ids: dict[str, int], company_ids: dict[str, int]):
        ja = r.job_analysis
        jobs.insert_summary({"user_id": user_id, "status_label": ja.status_label, "summary": ja.summary})
        jobs.insert_competencies(
            [{"user_id": user_id, "ncs_code": c.ncs_code, "name": c.name, "level": c.level,
              "grid_row": c.grid_row, "grid_col": c.grid_col, "sort_order": i} for i, c in enumerate(ja.competencies)],
            [{"user_id": user_id, "ncs_code": c.ncs_code, "course_code": code, "course_id": course_ids.get(code),
              "sort_order": j} for c in ja.competencies for j, code in enumerate(dict.fromkeys(c.evidence_courses))],
        )
        jobs.insert_common_competencies(
            [{"user_id": user_id, "competency_key": c.key, "name": c.name, "level": c.level, "evidence": c.evidence,
              "sort_order": i} for i, c in enumerate(ja.common_competencies)])
        for i, m in enumerate(ja.matches):
            match_id = jobs.insert_match({
                "user_id": user_id, "company_id": company_ids[m.company.code], "role": m.role, "pick": m.pick,
                "advice": m.advice, "certificates": list(m.certificates), "next_steps": list(m.next_steps), "sort_order": i,
            })
            jobs.insert_match_details(
                [{"match_id": match_id, "competency_key": key, "required": req, "sort_order": j}
                 for j, (key, req) in enumerate(m.requirements)],
                [{"match_id": match_id, "course_code": c.code, "course_id": course_ids.get(c.code), "course_name": c.name,
                  "semester_no": c.semester_no, "sort_order": j} for j, c in enumerate(m.recommended_courses)],
            )
        self.stats["job_analyses"] += 1
        self.stats["company_matches"] += len(ja.matches)

    def summary(self, records: list[StudentRecord]) -> str:
        jobs = [r.job_analysis for r in records if r.job_analysis]
        lines = [
            f"  학생 {len(records)}명 (직무분석 {len(jobs)}명)",
            f"  이수·수강 과목 {sum(len(r.courses) for r in records)}개, 자격증 {sum(len(r.certificates) for r in records)}개, "
            f"비교과 {sum(len(r.programs) for r in records)}개",
            f"  직무 역량 {sum(len(j.competencies) for j in jobs)}개, 공통 역량 {sum(len(j.common_competencies) for j in jobs)}개, "
            f"추천 기업 {sum(len(j.matches) for j in jobs)}건 (기업 {len(self._companies(records))}곳)",
        ]
        if self.stats:
            s = self.stats
            lines.append(f"  새 사용자 {s['new_users']}명, 갱신 {s['updated_users']}명, 비밀번호 재설정 {s['password_reset']}명")
            lines.append(f"  과목 목록에 없는 학수번호 {s['courses_unlinked']}개 (course_id NULL), "
                         f"비교과 프로그램 연결 {s['programs_linked']}개")
        return "\n".join(lines)
