"""트랙 세트(조합) DB 저장소 (MySQL, TrackComboStore 구현)

DB 표 (db/schema.sql)
- job_track_matches : 직업 ↔ 트랙 세트·학과 추천 (직업 선택 쪽 칸: track_score, track_reason, evidence, job_rank)
  * 트랙 2개: track1_id < track2_id (작은 id가 track1), 학과 1개: track1_id = 학과, track2_id = NULL
  * 같은 세트 찾기: (job_id, track1_id, track2_key) — track2_key = IFNULL(track2_id, 0) (DB가 계산하는 칸)
  * track_score: 1위 세트 점수 대비 비율 (1위 = 1.0000, 0~1)
  * evidence   : {courses: [{code, name, tracks, duty, weight}], missing_courses: [과목명]}
  * job_rank   : 이 직업에서 세트 순위 (1부터, 뽑은 세트 전부 저장)
- roadmaps + roadmap_courses : 세트를 골랐을 때 만든 로드맵 (user_id NULL, job_rank = 세트 순위, 요청 때만)
- 트랙 선택 → 직업 추천 : 같은 job_track_matches 행의 트랙 선택 쪽 칸 (job_score, job_reason, track_rank)
  * job_score: 1위 직업 점수 대비 비율 (0~1), track_rank: 이 세트에서 직업 순위 (점수 있는 직업 전부)
  * 직업 선택 쪽이 이미 쓴 행이면 그 행에 채움 (evidence는 직업 선택 쪽 것을 그대로 둠)
  * 근거는 읽을 때 그래프로 다시 계산 (TrackJobFinder, LLM 없음, 빠름)

코드 ↔ DB 연결
- 조합 키(key)는 그래프 트랙 코드로 만듦 → DB에는 트랙 이름(tracks.name)으로 찾아서 id로 저장
- 읽을 때 트랙 이름 → 그래프 트랙 코드 (TrackCatalog)로 되돌려서 같은 키를 만듦
- 과목별 이유(reasons)는 DB에 칸이 없어서 저장 안 함 → 읽을 때 ComboRoadmapBuilder가 다시 계산
"""
import json
import logging

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from app.domain.track_combo import ComboEvidence, ComboRoadmap, JobMatch, TrackCombo, combo_key
from app.repositories.db_roadmap_repository import DBRoadmapRepository
from app.repositories.track_catalog import DEPARTMENT, TRACK, TrackCatalog, track_kind

logger = logging.getLogger(__name__)

DUTY_SEP = ", "      # evidence.courses[].duty: 직무 이름 여러 개를 이 글자로 이음


def pair_of(ids: list[int]) -> tuple[int, int | None]:
    """세트의 트랙 id(정렬) → (track1_id, track2_id): 트랙 2개면 (작은 id, 큰 id), 학과 1개면 (학과 id, None)"""
    return (ids[0], ids[1]) if len(ids) == 2 else (ids[0], None)


# ======================================================================
# 조합 → DB 칸 값 (저장할 때)
# ======================================================================
def to_evidence(combo: TrackCombo) -> dict:
    """근거 JSON: 과목마다 1개 (그 과목이 들어 있는 조합 트랙 이름, 뽑은 직무, 점수에 더한 값 중 최고)"""
    by_course: dict[str, dict] = {}
    for ev in combo.evidence:
        c = by_course.setdefault(ev.course_code, {"code": ev.course_code, "name": ev.course_name,
                                                  "tracks": [], "duty": [], "weight": 0.0})
        if ev.track_name not in c["tracks"]:
            c["tracks"].append(ev.track_name)
        for d in ev.duties:
            if d not in c["duty"]:
                c["duty"].append(d)
        c["weight"] = round(max(c["weight"], ev.weight), 4)
    courses = [{**c, "duty": DUTY_SEP.join(c["duty"])} for c in by_course.values()]
    return {"courses": courses, "missing_courses": list(combo.missing_courses)}


def job_evidence(match: JobMatch) -> dict:
    """트랙 선택 쪽 근거 JSON (새 행일 때만 씀, 직업 선택 쪽과 같은 모양)"""
    return {"courses": [{"code": e.course_code, "name": e.course_name, "tracks": [e.track_name],
                         "duty": DUTY_SEP.join(e.duties), "weight": e.weight} for e in match.evidence],
            "missing_courses": []}


def to_score(combo: TrackCombo, top: float) -> float:
    """track_score: 1위 세트 점수 대비 비율 (0~1, 소수 4자리)"""
    return round(min(max(combo.score / top, 0.0), 1.0), 4) if top > 0 else 0.0


class DBTrackComboStore:
    # ==================================================================
    # engine : SQLAlchemy 엔진 (MySQL 접속)
    # catalog: 트랙 이름 ↔ 그래프 트랙 코드, 과목의 이수구분 (읽을 때 근거를 되돌림)
    # repo   : 로드맵 저장·읽기는 기존 DB 저장소(roadmaps, roadmap_courses)를 그대로 씀
    # ==================================================================
    def __init__(self, engine: Engine, catalog: TrackCatalog, repo: DBRoadmapRepository | None = None):
        self._engine = engine
        self._cat = catalog
        self._repo = repo or DBRoadmapRepository(engine)
        self._code_by_name = {t.name: code for code, t in catalog.tracks.items()}

    # ---------------- 트랙 세트 ----------------
    def has_combos(self, job_id: str) -> bool:
        with self._engine.connect() as conn:
            return conn.execute(
                text("SELECT 1 FROM job_track_matches m JOIN jobs j ON j.id = m.job_id "
                     "WHERE j.code = :code AND m.job_rank IS NOT NULL LIMIT 1"), {"code": job_id},
            ).first() is not None

    # ------------------------------------------------------------------
    # 세트 전부 저장 (이 직업의 직업 선택 쪽 값만 새로)
    #   1. track_rank가 없는 행(직업 선택 쪽만 쓰던 행)은 지움
    #   2. track_rank가 있는 행(트랙 선택 → 직업 추천 결과)은 남기고 직업 선택 쪽 칸만 비움
    #   3. 예전 세트 순위로 만든 로드맵(user_id NULL)은 지움 (순위가 바뀌면 맞지 않음)
    #   4. 세트마다 넣기 (남겨 둔 행과 같은 세트면 그 행에 채움)
    # ------------------------------------------------------------------
    def save_combos(self, job_id: str, combos: list[TrackCombo]) -> None:
        top = max((c.score for c in combos), default=0.0)
        with self._engine.begin() as conn:
            job = conn.execute(text("SELECT id FROM jobs WHERE code = :code"), {"code": job_id}).first()
            if job is None:
                logger.warning("    [DB] jobs에 없는 직업이라서 트랙 세트 저장 안 함: %s", job_id)
                return
            names = sorted({n for c in combos for n in c.track_names})
            track_ids = {}
            if names:
                stmt = text("SELECT name, MIN(id) AS id FROM tracks WHERE name IN :names GROUP BY name").bindparams(
                    bindparam("names", expanding=True))
                track_ids = {r.name: r.id for r in conn.execute(stmt, {"names": names})}
            conn.execute(text("DELETE FROM job_track_matches WHERE job_id = :job AND track_rank IS NULL"), {"job": job.id})
            conn.execute(text("UPDATE job_track_matches SET job_rank = NULL, track_score = NULL, track_reason = NULL "
                              "WHERE job_id = :job"), {"job": job.id})
            conn.execute(text("DELETE FROM roadmaps WHERE job_id = :job AND user_id IS NULL"), {"job": job.id})
            saved = 0
            for c in combos:
                ids = sorted(track_ids[n] for n in c.track_names if n in track_ids)
                if len(ids) != len(c.track_names):
                    logger.warning("    [DB] tracks에 없는 트랙이 있어서 세트를 건너뜀: %s", c.track_names)
                    continue
                t1, t2 = pair_of(ids)
                conn.execute(
                    text("INSERT INTO job_track_matches "
                         "(job_id, track1_id, track2_id, track_score, track_reason, evidence, job_rank) "
                         "VALUES (:job, :t1, :t2, :score, :reason, :evidence, :rank) "
                         "ON DUPLICATE KEY UPDATE track_score = VALUES(track_score), "
                         "track_reason = VALUES(track_reason), evidence = VALUES(evidence), job_rank = VALUES(job_rank)"),
                    {"job": job.id, "t1": t1, "t2": t2, "score": to_score(c, top), "reason": c.reason,
                     "evidence": json.dumps(to_evidence(c), ensure_ascii=False), "rank": c.rank},
                )
                saved += 1
        logger.info("    [DB] job_track_matches 저장: 직업 %s → 트랙 세트 %d개", job_id, saved)

    def list_combos(self, job_id: str) -> list[TrackCombo]:
        with self._engine.connect() as conn:
            rows = conn.execute(
                text("SELECT t1.name AS name1, t2.name AS name2, m.track_score, m.track_reason, m.evidence, m.job_rank "
                     "FROM job_track_matches m JOIN jobs j ON j.id = m.job_id "
                     "JOIN tracks t1 ON t1.id = m.track1_id LEFT JOIN tracks t2 ON t2.id = m.track2_id "
                     "WHERE j.code = :code AND m.job_rank IS NOT NULL ORDER BY m.job_rank"), {"code": job_id},
            ).all()
        combos = []
        for r in rows:
            names = [n for n in (r.name1, r.name2) if n]          # 학과 세트는 track2가 NULL → 1개
            codes = [self._code_by_name.get(n) for n in names]
            if None in codes:
                logger.warning("    [DB] 그래프 트랙 파일에 없는 트랙이라서 건너뜀: %s", names)
                continue
            order = sorted(range(len(codes)), key=lambda i: codes[i])  # 키와 같은 순서 (트랙 코드 순)
            codes, names = [codes[i] for i in order], [names[i] for i in order]
            evidence = r.evidence if isinstance(r.evidence, dict) else json.loads(r.evidence or "{}")
            combos.append(TrackCombo(
                key=combo_key(codes), track_codes=codes, track_names=names,
                score=float(r.track_score or 0), rank=r.job_rank, reason=r.track_reason or "",
                kind=DEPARTMENT if len(codes) == 1 and track_kind(names[0]) == DEPARTMENT else TRACK,
                evidence=self._evidence_from(evidence, dict(zip(names, codes))),
                missing_courses=list(evidence.get("missing_courses") or []),
            ))
        return combos

    def _evidence_from(self, evidence: dict, codes: dict[str, str]) -> list[ComboEvidence]:
        """근거 JSON(과목마다 1개) → 화면용 근거(과목 × 트랙마다 1개, 이수구분은 트랙 파일에서)"""
        out = []
        for c in evidence.get("courses") or []:
            isu = {t: cat for t, cat, _ in self._cat.tracks_of_course(c["code"])}
            duties = tuple(d for d in (c.get("duty") or "").split(DUTY_SEP) if d)
            for name in c.get("tracks") or []:
                code = codes.get(name, "")
                out.append(ComboEvidence(track_code=code, track_name=name, course_code=c["code"],
                                         course_name=c.get("name", ""), isu_type=isu.get(code, ""),
                                         weight=float(c.get("weight") or 0), duties=duties))
        return out

    # ---------------- 세트 로드맵 (roadmaps job_rank = 세트 순위) ----------------
    def _rank(self, job_id: str, key: str) -> int | None:
        return next((c.rank for c in self.list_combos(job_id) if c.key == key), None)

    def get_combo_roadmap(self, job_id: str, key: str) -> ComboRoadmap | None:
        """저장한 로드맵 (과목 → 학기만 있음, 이유·학기 표는 ComboRoadmapBuilder가 다시 채움)"""
        rank = self._rank(job_id, key)
        if rank is None or not self._repo.has_job_roadmap(job_id, rank):
            return None
        names = next(c.track_names for c in self.list_combos(job_id) if c.key == key)
        return ComboRoadmap(job_id=job_id, combo_key=key, track_names=names,
                            placements=self._repo.get_job_roadmap(job_id, rank), reasons={})

    # ------------------------------------------------------------------
    # 직업 선택 쪽에 없는 세트(트랙 선택 쪽에서 고름)를 맨 뒤 순위로 붙임
    #   - 이미 있으면 그 순위, 직업·트랙이 DB에 없으면 None
    # ------------------------------------------------------------------
    def append_combo(self, job_id: str, combo: TrackCombo) -> int | None:
        have = self._rank(job_id, combo.key)
        if have is not None:
            return have
        with self._engine.begin() as conn:
            job = conn.execute(text("SELECT id FROM jobs WHERE code = :code"), {"code": job_id}).first()
            ids = self._track_ids(conn, combo.track_names)
            if job is None or ids is None:
                logger.warning("    [DB] jobs·tracks에 없어서 세트를 못 붙임: %s %s", job_id, combo.track_names)
                return None
            rank = conn.execute(text("SELECT COALESCE(MAX(job_rank), 0) + 1 FROM job_track_matches WHERE job_id = :job"),
                                {"job": job.id}).scalar_one()
            t1, t2 = pair_of(ids)
            conn.execute(
                text("INSERT INTO job_track_matches (job_id, track1_id, track2_id, track_score, track_reason, evidence, job_rank) "
                     "VALUES (:job, :t1, :t2, :score, :reason, :evidence, :rank) "
                     "ON DUPLICATE KEY UPDATE track_score = VALUES(track_score), track_reason = VALUES(track_reason), "
                     "job_rank = VALUES(job_rank)"),
                {"job": job.id, "t1": t1, "t2": t2, "score": 0.0, "reason": combo.reason,
                 "evidence": json.dumps(to_evidence(combo), ensure_ascii=False), "rank": rank},
            )
        logger.info("    [DB] 직업 %s에 세트 %s를 %d위로 붙임", job_id, combo.track_names, rank)
        return rank

    def _track_ids(self, conn, names: list[str]) -> list[int] | None:
        """트랙 이름 → 정렬한 tracks.id (하나라도 없으면 None)"""
        if not names:
            return None
        stmt = text("SELECT name, MIN(id) AS id FROM tracks WHERE name IN :names GROUP BY name").bindparams(
            bindparam("names", expanding=True))
        found = {r.name: r.id for r in conn.execute(stmt, {"names": list(names)})}
        return sorted(found[n] for n in names) if all(n in found for n in names) else None

    # ---------------- 트랙 선택 → 직업 추천 (같은 행의 트랙 선택 쪽 칸) ----------------
    def _set_where(self, conn, track_codes: list[str]) -> dict | None:
        """세트 트랙 코드 → 찾기 값 {t1, t2, t2key} (t2: 학과면 None, t2key: 학과면 0). 트랙이 DB에 없으면 None"""
        ids = self._track_ids(conn, [self._cat.tracks[c].name for c in track_codes if c in self._cat.tracks])
        if ids is None or len(ids) != len(set(track_codes)):
            return None
        t1, t2 = pair_of(ids)
        return {"t1": t1, "t2": t2, "t2key": t2 or 0}

    def has_track_jobs(self, track_codes: list[str]) -> bool:
        with self._engine.connect() as conn:
            where = self._set_where(conn, track_codes)
            return where is not None and conn.execute(
                text("SELECT 1 FROM job_track_matches WHERE track1_id = :t1 AND track2_key = :t2key "
                     "AND track_rank IS NOT NULL LIMIT 1"), where,
            ).first() is not None

    # ------------------------------------------------------------------
    # 세트의 추천 직업 전부 저장 (이 세트의 트랙 선택 쪽 값만 새로)
    #   1. job_rank가 없는 행(트랙 선택 쪽만 쓰던 행)은 지움
    #   2. job_rank가 있는 행(직업 선택 결과)은 남기고 트랙 선택 쪽 칸만 비움
    #   3. 직업마다 넣기 (남겨 둔 행과 같은 직업이면 그 행에 채움, evidence는 그대로)
    # ------------------------------------------------------------------
    def save_track_jobs(self, track_codes: list[str], matches: list[JobMatch]) -> None:
        top = max((m.score for m in matches), default=0.0)
        with self._engine.begin() as conn:
            where = self._set_where(conn, track_codes)
            if where is None:
                logger.warning("    [DB] tracks에 없는 트랙이라서 직업 추천 저장 안 함: %s", track_codes)
                return
            conn.execute(text("DELETE FROM job_track_matches WHERE track1_id = :t1 AND track2_key = :t2key "
                              "AND job_rank IS NULL"), where)
            conn.execute(text("UPDATE job_track_matches SET track_rank = NULL, job_score = NULL, job_reason = NULL "
                              "WHERE track1_id = :t1 AND track2_key = :t2key"), where)
            jobs = {}
            if matches:
                stmt = text("SELECT code, id FROM jobs WHERE code IN :codes").bindparams(bindparam("codes", expanding=True))
                jobs = {r.code: r.id for r in conn.execute(stmt, {"codes": [m.job_id for m in matches]})}
            saved = 0
            for m in matches:
                if m.job_id not in jobs:
                    logger.warning("    [DB] jobs에 없는 직업이라서 건너뜀: %s %s", m.job_id, m.job_name)
                    continue
                conn.execute(
                    text("INSERT INTO job_track_matches (job_id, track1_id, track2_id, job_score, job_reason, evidence, track_rank) "
                         "VALUES (:job, :t1, :t2, :score, :reason, :evidence, :rank) "
                         "ON DUPLICATE KEY UPDATE job_score = VALUES(job_score), job_reason = VALUES(job_reason), "
                         "track_rank = VALUES(track_rank)"),
                    {**where, "job": jobs[m.job_id], "score": round(min(max(m.score / top, 0.0), 1.0), 4) if top else 0.0,
                     "reason": m.reason, "evidence": json.dumps(job_evidence(m), ensure_ascii=False), "rank": m.rank},
                )
                saved += 1
        logger.info("    [DB] job_track_matches 저장: 세트 %s → 추천 직업 %d개", track_codes, saved)

    def list_track_jobs(self, track_codes: list[str]) -> list[JobMatch]:
        """저장한 추천 직업 (근거는 비어 있음 → TrackJobFinder로 다시 계산해서 붙임)"""
        with self._engine.connect() as conn:
            where = self._set_where(conn, track_codes)
            if where is None:
                return []
            rows = conn.execute(
                text("SELECT j.code, j.name, m.job_score, m.job_reason, m.track_rank FROM job_track_matches m "
                     "JOIN jobs j ON j.id = m.job_id WHERE m.track1_id = :t1 AND m.track2_key = :t2key "
                     "AND m.track_rank IS NOT NULL ORDER BY m.track_rank"), where,
            ).all()
        return [JobMatch(job_id=r.code, job_name=r.name, score=float(r.job_score or 0), rank=r.track_rank,
                         reason=r.job_reason or "") for r in rows]

    def save_combo_roadmap(self, roadmap: ComboRoadmap) -> None:
        rank = self._rank(roadmap.job_id, roadmap.combo_key)
        if rank is None:
            logger.warning("    [DB] 저장된 트랙 세트가 아니라서 로드맵 저장 안 함: %s", roadmap.combo_key)
            return
        self._repo.save_job_roadmap(roadmap.job_id, roadmap.placements, job_rank=rank)
