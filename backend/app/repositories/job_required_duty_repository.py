"""직업에 필요한 직무 저장 (화면: 진로로드맵 옆에 '이 직업에 필요한 직무' 보여 주기용)

- 배치 분석 결과(job_duties)와 다른 표에 저장함
  * job_duties는 배치가 "이 직업은 분석 끝남" 표시로도 씀 → 여기 섞으면 배치가 과목 연결·로드맵을 건너뜀
- 표는 팀원이 DB에 만들 예정 → 이름·칼럼이 정해지면 TABLE과 아래 SQL만 맞추면 됨 (PROPOSED_DDL은 제안)
- 직업(jobs)과 직무(ncs_duties)는 이미 DB에 있어야 함 (job_import, base_data가 넣음). 없는 건 건너뛰고 보고함
- 직업마다 기존 것을 지우고 새로 넣음 → 여러 번 실행해도 결과가 같음
- 읽기(list_for_job): 화면 API가 직업 코드로 직무 목록을 꺼낼 때 씀 (계산·AI 없이 SELECT 한 번)
  * API는 직업 이름으로 받으므로 job_code_by_name으로 코드를 먼저 찾음 (GET /roadmap/duties?job=직업이름)
  * 표가 아직 없거나 DB 오류면 빈 목록 → 표가 생기기 전에도 서버가 안 깨짐
"""
import logging
from dataclasses import dataclass, field

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from app.repositories.ncs_files import JobDutyRow

logger = logging.getLogger(__name__)

TABLE = "job_required_duties"

PROPOSED_DDL = """
CREATE TABLE job_required_duties (
    job_id       SMALLINT UNSIGNED NOT NULL COMMENT '직업 ID',
    duty_id      INT UNSIGNED NOT NULL COMMENT '직무 ID',
    title_count  SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '이 직업으로 묶인 NCS 직책 수 (많을수록 대표 직무)',
    sort_order   SMALLINT NOT NULL DEFAULT 0 COMMENT '표시 순서',
    PRIMARY KEY (job_id, duty_id),
    KEY idx_job_required_duties_duty (duty_id),
    CONSTRAINT fk_job_required_duties_job  FOREIGN KEY (job_id)  REFERENCES jobs (id)       ON DELETE CASCADE,
    CONSTRAINT fk_job_required_duties_duty FOREIGN KEY (duty_id) REFERENCES ncs_duties (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='직업에 필요한 직무 (NCS 직책 매핑)';
"""


@dataclass(frozen=True)
class RequiredDuty:
    code: str           # NCS 세분류 코드
    name: str           # NCS 세분류명
    title_count: int    # 이 직업으로 묶인 NCS 직책 수 (많을수록 대표 직무)


@dataclass
class SaveReport:
    jobs: int = 0                                                   # 저장한 직업 수
    links: int = 0                                                  # 저장한 직업-직무 연결 수
    missing_jobs: list[str] = field(default_factory=list)          # DB jobs에 없는 직업코드
    missing_duties: list[tuple[str, str]] = field(default_factory=list)   # (직업코드, DB ncs_duties에 없는 세분류 코드)


class JobRequiredDutyRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def save_all(self, job_duties: dict[str, list[JobDutyRow]]) -> SaveReport:
        """한 트랜잭션으로 저장 (중간에 오류가 나면 전부 취소)"""
        report = SaveReport()
        with self._engine.begin() as conn:
            job_pks = self._pks(conn, "jobs", list(job_duties))
            duty_pks = self._pks(conn, "ncs_duties", sorted({r.duty_code for rows in job_duties.values() for r in rows}))
            for job_code, rows in job_duties.items():
                if job_code not in job_pks:
                    report.missing_jobs.append(job_code)
                    continue
                conn.execute(text(f"DELETE FROM {TABLE} WHERE job_id = :job"), {"job": job_pks[job_code]})
                order = 0
                for r in rows:
                    if r.duty_code not in duty_pks:
                        report.missing_duties.append((job_code, r.duty_code))
                        continue
                    conn.execute(
                        text(f"INSERT INTO {TABLE} (job_id, duty_id, title_count, sort_order) "
                             "VALUES (:job, :duty, :count, :ord)"),
                        {"job": job_pks[job_code], "duty": duty_pks[r.duty_code], "count": r.title_count, "ord": order},
                    )
                    order += 1
                    report.links += 1
                report.jobs += 1
        logger.info("[DB] %s 저장: 직업 %d개, 연결 %d개 (없는 직업 %d, 없는 직무 %d)", TABLE, report.jobs,
                    report.links, len(report.missing_jobs), len(report.missing_duties))
        return report

    def job_code_by_name(self, job_name: str) -> str | None:
        """직업 이름 → 직업 코드 (DB jobs에 없으면 None)"""
        with self._engine.connect() as conn:
            row = conn.execute(text("SELECT code FROM jobs WHERE name = :name"), {"name": job_name}).first()
        return row.code if row else None

    def list_for_job(self, job_code: str) -> list[RequiredDuty]:
        """직업 코드 → 필요한 직무 목록 (저장한 순서). 없는 직업이면 빈 목록"""
        try:
            with self._engine.connect() as conn:
                rows = conn.execute(
                    text(f"SELECT d.code, d.name, r.title_count FROM {TABLE} r "
                         "JOIN jobs j ON j.id = r.job_id JOIN ncs_duties d ON d.id = r.duty_id "
                         "WHERE j.code = :code ORDER BY r.sort_order, d.code"),
                    {"code": job_code},
                ).all()
        except DBAPIError as e:                                     # 표가 아직 없음 등
            logger.warning("[DB] %s를 못 읽음 → 빈 목록 (%s)", TABLE, e.orig)
            return []
        return [RequiredDuty(r.code, r.name, int(r.title_count)) for r in rows]

    @staticmethod
    def _pks(conn, table: str, codes: list[str]) -> dict[str, int]:
        """code → DB id"""
        if not codes:
            return {}
        stmt = text(f"SELECT id, code FROM {table} WHERE code IN :codes").bindparams(bindparam("codes", expanding=True))
        return {r.code: r.id for r in conn.execute(stmt, {"codes": codes})}
