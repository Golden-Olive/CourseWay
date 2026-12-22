"""테스트용 인증 도우미: 테스트 JWT 비밀키, 가짜 계정 저장소, 토큰 헤더"""
import os
from unittest import mock

from app.auth.passwords import hash_password
from app.auth.tokens import create_access_token

TEST_JWT_SECRET = "test-secret-for-unit-tests-only-0123456789"
TEST_PASSWORD = "test1234"


def patch_jwt_env(testcase, **extra):
    """테스트 동안만 JWT_SECRET 환경변수를 넣음 (.env 값보다 먼저 읽힘)"""
    patcher = mock.patch.dict(os.environ, {"JWT_SECRET": TEST_JWT_SECRET, "JWT_EXPIRE_MINUTES": "120", **extra})
    patcher.start()
    testcase.addCleanup(patcher.stop)


def auth_header(student_id: str) -> dict:
    return {"Authorization": f"Bearer {create_access_token(student_id)}"}


class FakeAccountRepository:
    """학번 → 비밀번호 해시 (모두 TEST_PASSWORD), 로그인 기록은 logins에 쌓임"""

    def __init__(self, student_ids):
        hashed = hash_password(TEST_PASSWORD)
        self.hashes = {sid: hashed for sid in student_ids}
        self.logins = []

    def get_password_hash(self, student_id):
        return self.hashes.get(student_id)

    def record_login(self, student_id):
        self.logins.append(student_id)
