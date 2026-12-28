"""JWT 접근 토큰 (HS256)

- 비밀키: JWT_SECRET (backend/.env), 32자 이상이어야 함. 없으면 AuthConfigError → API는 503
- 만료: JWT_EXPIRE_MINUTES (기본 1440분 = 하루). 쓰는 동안은 POST /students/token/refresh로 새로 받음
- sub = 학번 (users.login_id). 토큰에는 학번 말고 개인정보를 넣지 않음
"""
from datetime import datetime, timedelta, timezone

import jwt

from app.helpers.env import load_env_value

ALGORITHM = "HS256"
DEFAULT_EXPIRE_MINUTES = 1440
MIN_SECRET_LEN = 32


class AuthConfigError(RuntimeError):
    """서버 설정 문제 (JWT_SECRET 없음 등)"""


class InvalidTokenError(Exception):
    """토큰이 없거나, 위조됐거나, 만료됨"""


def _secret() -> str:
    secret = load_env_value("JWT_SECRET")
    if len(secret) < MIN_SECRET_LEN:
        raise AuthConfigError(f"backend/.env에 JWT_SECRET을 {MIN_SECRET_LEN}자 이상으로 넣어 주세요")
    return secret


def expire_minutes() -> int:
    raw = load_env_value("JWT_EXPIRE_MINUTES")
    try:
        minutes = int(raw) if raw else DEFAULT_EXPIRE_MINUTES
    except ValueError:
        raise AuthConfigError("JWT_EXPIRE_MINUTES는 정수(분)여야 합니다")
    if minutes <= 0:
        raise AuthConfigError("JWT_EXPIRE_MINUTES는 1 이상이어야 합니다")
    return minutes


def check_config() -> int:
    """비밀키·만료 설정을 확인하고 만료(분)를 돌려줌 (문제면 AuthConfigError)"""
    _secret()
    return expire_minutes()


def create_access_token(student_id: str, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    payload = {"sub": student_id, "iat": now, "exp": now + timedelta(minutes=expire_minutes()), "type": "access"}
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> str:
    """검증된 토큰의 학번을 돌려줌. 잘못된 토큰은 InvalidTokenError, 설정 문제는 AuthConfigError"""
    secret = _secret()
    try:
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]})
    except jwt.PyJWTError as e:
        raise InvalidTokenError(str(e)) from e
    sub = payload.get("sub")
    if payload.get("type") != "access" or not isinstance(sub, str) or not sub:
        raise InvalidTokenError("토큰 형식이 맞지 않습니다")
    return sub
