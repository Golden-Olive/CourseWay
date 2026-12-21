"""직무분석 데이터 접근 (Repository 패턴)

- 직무분석 데이터는 지금 JSON 파일(backend/input/job_analysis_fake.json)에서 읽음
- 라우터는 JobAnalysisRepository 인터페이스만 알고, 나중에 DB나 실제 분석 결과로 바꿔도 라우터는 그대로
"""
import json
from pathlib import Path
from typing import Protocol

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
