"""로그인 계정 접근 (비밀번호 해시, 마지막 로그인 시각)

- 학생 정보(StudentRepository)와 나눠서, 비밀번호 해시는 로그인 코드만 만지게 함
- 해시는 응답·로그에 절대 넣지 않음
"""
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.engine import Engine


class UserAccountRepository(Protocol):
    def get_password_hash(self, student_id: str) -> str | None:
        """학번의 비밀번호 해시 (없는 학번이면 None)"""

    def record_login(self, student_id: str) -> None:
        """마지막 로그인 시각 갱신 (UTC)"""


class DbUserAccountRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def get_password_hash(self, student_id: str) -> str | None:
        with self._engine.connect() as conn:
            return conn.execute(text("SELECT password_hash FROM users WHERE login_id = :id"),
                                {"id": student_id}).scalar_one_or_none()

    def record_login(self, student_id: str) -> None:
        with self._engine.begin() as conn:
            conn.execute(text("UPDATE users SET last_login_at = UTC_TIMESTAMP() WHERE login_id = :id"), {"id": student_id})
