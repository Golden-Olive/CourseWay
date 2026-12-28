"""유저별 로드맵 기록 (user_roadmaps: 유저 ↔ 로드맵 해시)

- 로드맵 본체(roadmaps)는 (직업, 트랙 세트)마다 1개를 모두가 같이 쓰고, 여기에는 누가 열었는지와 고른 과목만 저장
- 같은 유저가 같은 (직업, 세트)를 다시 열면 새 행을 만들지 않고 last_opened_at만 바꿈
- 해시는 직업 코드 + 트랙 코드로 만듦 (domain/track_combo.py roadmap_hash) → 다시 분석해도 바뀌지 않음
- 개인정보 표라 검색·CRAG 저장소에서는 읽지 않음
"""
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from app.domain.track_combo import roadmap_hash


@dataclass(frozen=True)
class UserRoadmap:
    hash: str
    job_name: str
    track_set: str                          # API의 set 값 (트랙 코드를 정렬해서 쉼표로 이음)
    selected_courses: list[str] | None      # 고른 과목의 학수번호, None이면 고친 적 없음 (전체 선택)
    created_at: datetime
    last_opened_at: datetime


class UserRoadmapRepository(Protocol):
    def record_open(self, student_id: str, job_id: str, track_codes: list[str]) -> UserRoadmap | None:
        """로드맵을 열었다고 기록하고 그 기록을 돌려줌 (학생·직업이 DB에 없으면 None). 고른 과목은 그대로 둠"""

    def list_for(self, student_id: str) -> list[UserRoadmap]:
        """이 학생의 로드맵 (최근에 연 순서)"""

    def get(self, student_id: str, hash_: str) -> UserRoadmap | None:
        """이 학생의 로드맵 1개 (이 학생의 기록에 없는 해시면 None)"""

    def course_info(self, codes: list[str]) -> dict[str, tuple[str, int | None]]:
        """학수번호 → (과목 이름, 학점). 과목 표에 없는 학수번호는 빠짐"""

    def save_courses(self, student_id: str, hash_: str, courses: list[str] | None) -> bool:
        """고른 과목 저장. 이 학생의 기록에 없는 해시면 False"""


class DbUserRoadmapRepository:
    _SELECT = ("SELECT ur.roadmap_hash, j.name AS job_name, ur.track_set, ur.selected_courses, ur.created_at, ur.last_opened_at "
               "FROM user_roadmaps ur JOIN users u ON u.id = ur.user_id JOIN jobs j ON j.id = ur.job_id "
               "WHERE u.login_id = :student ")

    def __init__(self, engine: Engine):
        self._engine = engine

    def record_open(self, student_id: str, job_id: str, track_codes: list[str]) -> UserRoadmap | None:
        key = roadmap_hash(job_id, track_codes)
        with self._engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO user_roadmaps (user_id, roadmap_hash, job_id, track_set, created_at, last_opened_at) "
                "SELECT u.id, :hash, j.id, :track_set, UTC_TIMESTAMP(), UTC_TIMESTAMP() "
                "FROM users u JOIN jobs j ON j.code = :job WHERE u.login_id = :student "
                "ON DUPLICATE KEY UPDATE last_opened_at = UTC_TIMESTAMP()"
            ), {"hash": key, "track_set": ",".join(sorted(track_codes)), "job": job_id, "student": student_id})
            return self._find(conn, student_id, key)

    def get(self, student_id: str, hash_: str) -> UserRoadmap | None:
        with self._engine.connect() as conn:
            return self._find(conn, student_id, hash_)

    def _find(self, conn, student_id: str, hash_: str) -> UserRoadmap | None:
        row = conn.execute(text(self._SELECT + "AND ur.roadmap_hash = :hash"),
                           {"student": student_id, "hash": hash_}).first()
        return self._parse(row) if row else None

    def course_info(self, codes: list[str]) -> dict[str, tuple[str, int | None]]:
        if not codes:
            return {}
        stmt = text("SELECT code, name, credits FROM courses WHERE code IN :codes").bindparams(
            bindparam("codes", expanding=True))
        with self._engine.connect() as conn:
            return {r.code: (r.name, r.credits) for r in conn.execute(stmt, {"codes": codes})}

    def list_for(self, student_id: str) -> list[UserRoadmap]:
        with self._engine.connect() as conn:
            rows = conn.execute(text(self._SELECT + "ORDER BY ur.last_opened_at DESC, ur.created_at DESC, ur.roadmap_hash"),
                                {"student": student_id}).all()
        return [self._parse(r) for r in rows]

    def save_courses(self, student_id: str, hash_: str, courses: list[str] | None) -> bool:
        with self._engine.begin() as conn:
            # 같은 값을 다시 저장하면 바뀐 행이 0개일 수 있어서, 있는지는 먼저 따로 확인
            user_id = conn.execute(text(
                "SELECT ur.user_id FROM user_roadmaps ur JOIN users u ON u.id = ur.user_id "
                "WHERE u.login_id = :student AND ur.roadmap_hash = :hash FOR UPDATE"
            ), {"student": student_id, "hash": hash_}).scalar_one_or_none()
            if user_id is None:
                return False
            conn.execute(text("UPDATE user_roadmaps SET selected_courses = :courses "
                              "WHERE user_id = :uid AND roadmap_hash = :hash"),
                         {"courses": None if courses is None else json.dumps(courses, ensure_ascii=False),
                          "uid": user_id, "hash": hash_})
        return True

    @staticmethod
    def _parse(row) -> UserRoadmap:
        courses = row.selected_courses
        return UserRoadmap(hash=row.roadmap_hash, job_name=row.job_name, track_set=row.track_set,
                           selected_courses=json.loads(courses) if isinstance(courses, str) else courses,
                           created_at=row.created_at, last_opened_at=row.last_opened_at)
