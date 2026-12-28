"""비밀번호 해시(app.auth.passwords)와 JWT(app.auth.tokens) 테스트

실행 (backend 폴더에서):
    courseway-venv\\Scripts\\python.exe -m unittest tests.test_auth -v
"""
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import jwt

from app.auth.passwords import hash_password, verify_password
from app.auth.tokens import (
    ALGORITHM, AuthConfigError, InvalidTokenError, check_config, create_access_token, decode_access_token,
)
from tests.auth_helpers import TEST_JWT_SECRET, patch_jwt_env


class PasswordTest(unittest.TestCase):
    def test_hash_and_verify(self):
        stored = hash_password("test1234")
        self.assertTrue(stored.startswith("scrypt$"))
        self.assertNotIn("test1234", stored)
        self.assertTrue(verify_password("test1234", stored))
        self.assertFalse(verify_password("test12345", stored))

    def test_salt_differs(self):
        self.assertNotEqual(hash_password("same"), hash_password("same"))

    def test_malformed_hash_is_false(self):
        for bad in ("", "plain-text", "bcrypt$1$2$3$aa$bb", "scrypt$x$8$1$zz$zz", None):
            self.assertFalse(verify_password("pw", bad))

    def test_empty_password_rejected(self):
        with self.assertRaises(ValueError):
            hash_password("")


class TokenTest(unittest.TestCase):
    def setUp(self):
        patch_jwt_env(self)

    def test_roundtrip(self):
        self.assertEqual(decode_access_token(create_access_token("2471256")), "2471256")

    def test_expired(self):
        old = datetime.now(timezone.utc) - timedelta(minutes=121)
        with self.assertRaises(InvalidTokenError):
            decode_access_token(create_access_token("2471256", now=old))

    def test_forged_signature(self):
        forged = jwt.encode({"sub": "2471256", "exp": datetime.now(timezone.utc) + timedelta(minutes=5), "type": "access"},
                            "another-secret-another-secret-another-secret", algorithm=ALGORITHM)
        with self.assertRaises(InvalidTokenError):
            decode_access_token(forged)

    def test_alg_none_rejected(self):
        unsigned = jwt.encode({"sub": "2471256", "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
                               "type": "access"}, key=None, algorithm="none")
        with self.assertRaises(InvalidTokenError):
            decode_access_token(unsigned)

    def test_missing_sub_or_wrong_type(self):
        exp = datetime.now(timezone.utc) + timedelta(minutes=5)
        for payload in ({"exp": exp, "type": "access"}, {"sub": "2471256", "exp": exp, "type": "refresh"}):
            with self.assertRaises(InvalidTokenError):
                decode_access_token(jwt.encode(payload, TEST_JWT_SECRET, algorithm=ALGORITHM))

    def test_short_or_missing_secret(self):
        for value in ("", "short"):
            with mock.patch("app.auth.tokens.load_env_value", side_effect=lambda k, v=value: v if k == "JWT_SECRET" else ""):
                with self.assertRaises(AuthConfigError):
                    create_access_token("2471256")

    def test_expire_minutes(self):
        self.assertEqual(check_config(), 120)
        with mock.patch("app.auth.tokens.load_env_value", side_effect=lambda k: TEST_JWT_SECRET if k == "JWT_SECRET" else ""):
            self.assertEqual(check_config(), 1440)                   # 설정이 없으면 하루
        for bad in ("0", "abc"):
            patch_jwt_env(self, JWT_EXPIRE_MINUTES=bad)
            with self.assertRaises(AuthConfigError):
                check_config()


if __name__ == "__main__":
    unittest.main()
