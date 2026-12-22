"""직무분석 데이터 접근 (Repository 패턴)

- API는 DB 저장소(DbJobAnalysisRepository: user_job_analyses, user_competencies, user_company_matches 등)를 씀
  (데이터는 python -m app.user_import 로 input/job_analysis_fake.json에서 적재)
- JSON 저장소(JsonJobAnalysisRepository)는 DB 없이 돌리는 테스트용으로 남겨 둠
- 라우터는 JobAnalysisRepository 인터페이스만 앎
- 개인정보 표라 검색·CRAG 저장소에서는 읽지 않음
"""
import json
from collections import defaultdict
from pathlib import Path
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.repositories.student_repository import semester_label
from app.domain.models import (
    CommonCompetency,
    CompanyMatch,
    CompanyRequirement,
    Competency,
    JobAnalysis,
    RecommendedCourse,
)


# ======================================================================
# 저장소 인터페이스
# ======================================================================
class JobAnalysisRepository(Protocol):
    def get_job_analysis(self, student_id: str) -> JobAnalysis | None:
        """학번으로 직무분석 1건 찾기 (없으면 None)"""


# ======================================================================
# JSON 파일 저장소
#   - 생성할 때 파일을 한 번 읽어서 {학번: JobAnalysis}로 보관
#   - 파일이 없거나 JSON 형식이 틀리면 만들 때 오류가 남 (FileNotFoundError, ValueError, KeyError)
#   - 역량과 기업 순서는 JSON 순서 그대로
# ======================================================================
class JsonJobAnalysisRepository:
    def __init__(self, path: Path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self._analyses = {s["student_id"]: self._parse(s) for s in data["students"]}

    def get_job_analysis(self, student_id: str) -> JobAnalysis | None:
        return self._analyses.get(student_id)

    @classmethod
    def _parse(cls, raw: dict) -> JobAnalysis:
        profile = raw["profile"]
        return JobAnalysis(
            student_id=raw["student_id"],
            name=profile["name"],
            status=profile["status"],
            majors=tuple(profile["majors"]),
            summary=profile["summary"],
            competencies=tuple(
                Competency(
                    id=c["id"],
                    ncs_code=c["ncs_code"],
                    name=c["name"],
                    level=c["level"],
                    grid=(c["grid"][0], c["grid"][1]),
                    evidence_courses=tuple(c.get("evidence_courses", [])),
                )
                for c in raw["competencies"]
            ),
            common_competencies=tuple(
                CommonCompetency(id=c["id"], name=c["name"], level=c["level"], evidence=c.get("evidence", ""))
                for c in raw["common_competencies"]
            ),
            owned_certificates=tuple(raw["owned_certificates"]),
            companies=tuple(cls._parse_company(c) for c in raw["companies"]),
        )

    @staticmethod
    def _parse_company(raw: dict) -> CompanyMatch:
        return CompanyMatch(
            id=raw["id"],
            name=raw["name"],
            role=raw["role"],
            industry=raw["industry"],
            website=raw["website"],
            description=raw["description"],
            pick=raw["pick"],
            certificates=tuple(raw["certificates"]),
            advice=raw["advice"],
            requirements=tuple(CompanyRequirement(id=r["id"], required=r["required"]) for r in raw["requirements"]),
            recommended_courses=tuple(
                RecommendedCourse(code=c["course_code"], name=c["course_name"], semester=c["semester"])
                for c in raw.get("recommended_courses", [])
            ),
            next_steps=tuple(raw.get("next_steps", [])),
        )


# ======================================================================
# DB 저장소
#   - 이름은 users, 전공은 user_tracks, 보유 자격증은 user_certificates에서 가져옴 (직무분석 표에 중복 저장 안 함)
#   - 직무분석 요약(user_job_analyses)이 없으면 None
#   - 모든 목록은 sort_order 순 (JSON 순서 그대로)
# ======================================================================
class DbJobAnalysisRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def get_job_analysis(self, student_id: str) -> JobAnalysis | None:
        with self._engine.connect() as conn:
            head = conn.execute(text(
                "SELECT u.id, u.login_id, u.name, a.status_label, a.summary "
                "FROM users u JOIN user_job_analyses a ON a.user_id = u.id WHERE u.login_id = :id"
            ), {"id": student_id}).first()
            if head is None:
                return None
            uid = {"uid": head.id}
            majors = conn.execute(text(
                "SELECT t.name FROM user_tracks ut JOIN tracks t ON t.id = ut.track_id "
                "WHERE ut.user_id = :uid ORDER BY ut.priority"), uid).scalars().all()
            certificates = conn.execute(text(
                "SELECT name FROM user_certificates WHERE user_id = :uid ORDER BY sort_order"), uid).scalars().all()
            competencies = conn.execute(text(
                "SELECT ncs_code, name, level, grid_row, grid_col FROM user_competencies "
                "WHERE user_id = :uid ORDER BY sort_order"), uid).all()
            evidence = defaultdict(list)
            for r in conn.execute(text(
                    "SELECT ncs_code, course_code FROM user_competency_courses "
                    "WHERE user_id = :uid ORDER BY ncs_code, sort_order"), uid):
                evidence[r.ncs_code].append(r.course_code)
            common = conn.execute(text(
                "SELECT competency_key, name, level, evidence FROM user_common_competencies "
                "WHERE user_id = :uid ORDER BY sort_order"), uid).all()
            matches = conn.execute(text(
                "SELECT m.id, c.code, c.name, m.role, c.industry, c.website, c.description, m.pick, m.certificates, "
                "m.advice, m.next_steps FROM user_company_matches m JOIN companies c ON c.id = m.company_id "
                "WHERE m.user_id = :uid ORDER BY m.sort_order"), uid).all()
            requirements, courses = defaultdict(list), defaultdict(list)
            for r in conn.execute(text(
                    "SELECT r.match_id, r.competency_key, r.required FROM user_company_requirements r "
                    "JOIN user_company_matches m ON m.id = r.match_id WHERE m.user_id = :uid "
                    "ORDER BY r.match_id, r.sort_order"), uid):
                requirements[r.match_id].append(CompanyRequirement(id=r.competency_key, required=r.required))
            for r in conn.execute(text(
                    "SELECT k.match_id, k.course_code, k.course_name, k.semester_no FROM user_company_courses k "
                    "JOIN user_company_matches m ON m.id = k.match_id WHERE m.user_id = :uid "
                    "ORDER BY k.match_id, k.sort_order"), uid):
                courses[r.match_id].append(RecommendedCourse(
                    code=r.course_code, name=r.course_name,
                    semester=semester_label(r.semester_no)))

        return JobAnalysis(
            student_id=head.login_id,
            name=head.name,
            status=head.status_label,
            majors=tuple(majors),
            summary=head.summary or "",
            competencies=tuple(
                Competency(id=c.ncs_code, ncs_code=c.ncs_code, name=c.name, level=c.level,
                           grid=(c.grid_row, c.grid_col), evidence_courses=tuple(evidence[c.ncs_code]))
                for c in competencies
            ),
            common_competencies=tuple(
                CommonCompetency(id=c.competency_key, name=c.name, level=c.level, evidence=c.evidence or "")
                for c in common
            ),
            owned_certificates=tuple(certificates),
            companies=tuple(
                CompanyMatch(
                    id=m.code, name=m.name, role=m.role, industry=m.industry or "", website=m.website or "",
                    description=m.description or "", pick=bool(m.pick), certificates=tuple(_json_list(m.certificates)),
                    advice=m.advice or "", requirements=tuple(requirements[m.id]),
                    recommended_courses=tuple(courses[m.id]), next_steps=tuple(_json_list(m.next_steps)),
                )
                for m in matches
            ),
        )


def _json_list(value) -> list[str]:
    """MySQL JSON 칼럼은 드라이버에 따라 문자열로 올 수 있음"""
    if value is None:
        return []
    return json.loads(value) if isinstance(value, (str, bytes)) else list(value)
