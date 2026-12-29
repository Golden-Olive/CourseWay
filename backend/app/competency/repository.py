"""직업공통능력·비교과 DB 저장소 (Repository 패턴)

읽는 표 (팀원 적재: competency_import, program_import)
- ncs_competency_areas, ncs_competencies : 영역 7 → 하위능력 21
- programs                              : 비교과 프로그램
쓰는 표 (이 모듈)
- program_ncs_competencies : 프로그램 → 하위능력 점수·이유 (프로그램마다 1개 이상 → 행이 있으면 매칭 끝남)
- job_ncs_competencies     : 직업 → 하위능력 점수·순위·이유 (21개 전부 → 행이 있으면 계산 끝남)
"""
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .models import Competency, CompetencyScore, Program

SUMMARY_LEN = 300      # 요약이 없으면 상세 내용 앞부분을 요약으로 씀


class DBCompetencyRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    # ---------------- 읽기 ----------------
    def list_competencies(self) -> list[Competency]:
        with self._engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT c.code, c.name, c.description, a.code AS area_code, a.name AS area_name "
                "FROM ncs_competencies c JOIN ncs_competency_areas a ON a.id = c.area_id ORDER BY c.code"
            )).all()
        return [Competency(r.code, r.name, r.area_code, r.area_name, r.description or "") for r in rows]

    def list_programs(self) -> list[Program]:
        with self._engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT id, title, category, point, url, summary, detail_text, "
                "apply_start, apply_end, run_start, run_end FROM programs "
                "WHERE status_filter <> 'closed/end' ORDER BY id"   # 마감(종료)된 프로그램은 추천·검색 후보에서 뺌 (이수 내역은 따로 읽음)
            )).all()
        return [Program(r.id, r.title, r.category or "", int(r.point or 0), r.url or "",
                        (r.summary or (r.detail_text or "")[:SUMMARY_LEN]).strip(),
                        r.apply_start, r.apply_end, r.run_start, r.run_end) for r in rows]

    def matched_program_ids(self) -> set[int]:
        with self._engine.connect() as conn:
            return {r[0] for r in conn.execute(text("SELECT DISTINCT program_id FROM program_ncs_competencies"))}

    def program_scores(self) -> dict[int, dict[str, float]]:
        """프로그램 id → {하위능력코드: 점수}"""
        out: dict[int, dict[str, float]] = {}
        with self._engine.connect() as conn:
            for r in conn.execute(text(
                "SELECT p.program_id, c.code, p.score FROM program_ncs_competencies p "
                "JOIN ncs_competencies c ON c.id = p.competency_id"
            )):
                out.setdefault(r.program_id, {})[r.code] = float(r.score)
        return out

    def job_scores(self, job_code: str) -> list[CompetencyScore]:
        """직업의 하위능력 점수 (순위 순). 없으면 빈 목록 = 아직 계산 안 함"""
        with self._engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT c.code, m.score, m.reason FROM job_ncs_competencies m "
                "JOIN jobs j ON j.id = m.job_id JOIN ncs_competencies c ON c.id = m.competency_id "
                "WHERE j.code = :job ORDER BY m.competency_rank"
            ), {"job": job_code}).all()
        return [CompetencyScore(r.code, float(r.score), r.reason or "") for r in rows]

    # ---------------- 쓰기 ----------------
    def save_program_scores(self, scores: dict[int, list[CompetencyScore]]) -> None:
        """프로그램마다 기존 점수를 지우고 새로 넣음"""
        items = {pid: s for pid, s in scores.items() if s}
        if not items:
            return
        with self._engine.begin() as conn:
            conn.execute(text("DELETE FROM program_ncs_competencies WHERE program_id = :pid"),
                         [{"pid": pid} for pid in items])
            conn.execute(text(
                "INSERT INTO program_ncs_competencies (program_id, competency_id, score, reason) "
                "SELECT :pid, c.id, :score, :reason FROM ncs_competencies c WHERE c.code = :code"
            ), [{"pid": pid, "code": s.code, "score": round(s.score, 4), "reason": s.reason or None}
                for pid, ss in items.items() for s in ss])

    def save_job_scores(self, job_code: str, scores: list[CompetencyScore]) -> None:
        """직업의 점수를 지우고 순서대로 넣음 (순위 = 넘겨받은 순서)"""
        if not scores:
            return
        with self._engine.begin() as conn:
            conn.execute(text("DELETE m FROM job_ncs_competencies m JOIN jobs j ON j.id = m.job_id WHERE j.code = :job"),
                         {"job": job_code})
            conn.execute(text(
                "INSERT INTO job_ncs_competencies (job_id, competency_id, score, competency_rank, reason) "
                "SELECT j.id, c.id, :score, :rank, :reason FROM jobs j JOIN ncs_competencies c ON c.code = :code "
                "WHERE j.code = :job"
            ), [{"job": job_code, "code": s.code, "score": round(s.score, 4), "rank": rank, "reason": s.reason or None}
                for rank, s in enumerate(scores, 1)])
