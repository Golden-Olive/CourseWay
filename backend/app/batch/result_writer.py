"""배치 결과를 직업마다 JSON 파일로 저장 (잘 뽑혔는지 눈으로 확인하는 용도)

저장 위치 기본값: backend/output/roadmap/직업이름.json (직업 1개 = 파일 1개, 실행할 때마다 덮어씀)
내용: 직업 → 직무(연관 점수) → 과목(기여도) + 기본 로드맵(학기별 과목, 학점 합계)
값은 배치가 끝난 뒤 DB(저장소)에서 다시 읽어서 씀 → 실제로 저장된 내용과 같음
전체 요약(성공·실패, 과목 없는 직업)은 로그로 출력
"""
import json
import logging
from dataclasses import asdict
import re
from datetime import datetime
from pathlib import Path

from app.domain.models import Job
from app.repositories.roadmap_repository import RoadmapRepository

from .job_builder import BuildReport

logger = logging.getLogger(__name__)

DEFAULT_RESULT_DIR = Path(__file__).resolve().parents[2] / "output" / "roadmap"
SEMESTERS = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]


def _file_name(name: str) -> str:
    """직업 이름 → 파일 이름 (Windows에서 못 쓰는 글자 \\ / : * ? " < > | 는 _ 로)"""
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "unknown"


def _state(r: BuildReport) -> str:
    return "이미 있음" if r.cached else ("완료" if r.done else "일부 실패")


def _evidence(ev) -> dict | None:
    """CRAG 근거 → JSON (이번 실행에서 새로 분석한 직무만 있음, 재사용한 직무는 None)"""
    if ev is None:
        return None
    return {
        "action": ev.action.value if ev.action else None,   # correct / ambiguous / incorrect (그래프만이면 None)
        "web_query": ev.web_query,                          # 웹 검색어 (웹 검색 안 했으면 None)
        "documents": [
            {"source": doc.source.value, "score": doc.score, "content": doc.content, "url": doc.url}
            for doc in ev.documents
        ],
    }


def _job_result(repo: RoadmapRepository, job: Job, report: BuildReport, courses: dict) -> dict:
    duties = []
    for d in repo.list_job_duties(job.id):
        links = sorted(repo.list_links(duty_ids=[d.id]), key=lambda l: -l.weight)
        duties.append({
            "code": d.id,
            "name": d.name,
            "relevance": d.relevance,
            "courses": [
                {"code": l.course_id, "name": courses[l.course_id].name if l.course_id in courses else "", "weight": l.weight}
                for l in links
            ],
        })

    roadmap = {}
    for code, no in sorted(repo.get_job_roadmap(job.id).items(), key=lambda x: x[1]):
        c = courses.get(code)
        sem = roadmap.setdefault(SEMESTERS[no - 1], {"credits": 0, "courses": []})
        sem["courses"].append({
            "code": code, "name": c.name if c else "", "credit": c.credit if c else None,
            "reason": report.reasons.get(code, ""),
        })
        sem["credits"] += (c.credit or 0) if c else 0

    for d in duties:
        d["evidence"] = _evidence(report.evidence.get(d["code"]))

    return {
        "job": job.name,
        "code": job.id,
        "state": _state(report),
        "failed_duties": report.failed,
        "tracks": report.tracks,
        "duties": duties,
        "roadmap": roadmap,
        "fills": report.fills,          # 빈 학기 웹 보충 기록 (학기, 웹 검색어, 고른 과목, 근거)
        "combos": [asdict(c) for c in report.combos],   # 트랙 조합 전부 (점수순, 추천 이유·근거 포함, #78)
        "timings": report.timings,      # 단계별 걸린 시간(초), 재사용해서 안 한 단계는 null
    }


def write_result(
    repo: RoadmapRepository, jobs: list[Job], reports: list[BuildReport],
    meta: dict, out_dir: Path = DEFAULT_RESULT_DIR,
) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    courses = {c.id: c for c in repo.list_courses()}
    generated_at = datetime.now().isoformat(timespec="seconds")

    used: set[str] = set()
    without_courses = []
    for job, r in zip(jobs, reports):
        result = _job_result(repo, job, r, courses)
        if not any(d["courses"] for d in result["duties"]):
            without_courses.append(job.name)
        name = _file_name(job.name)
        if name in used:                       # 이름이 같은 직업은 코드를 붙여서 구분
            name = f"{name}_{job.id}"
        used.add(name)
        data = {"generated_at": generated_at, **meta, **result}
        (out_dir / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    logger.info("결과 저장: %s (직업 %d개 = 파일 %d개)", out_dir, len(jobs), len(used))
    logger.info("  성공 %d, 실패 %d, 과목 없는 직업 %d개 %s",
                sum(1 for r in reports if r.done), sum(1 for r in reports if not r.done),
                len(without_courses), without_courses or "")
    return out_dir
