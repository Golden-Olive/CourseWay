"""비밀번호 해시 (표준 라이브러리 scrypt, 새 의존성 없음)

- 저장 형식: scrypt$n$r$p$salt(hex)$hash(hex) → 나중에 강도(n)를 올려도 예전 해시를 그대로 검증할 수 있음
- 검증은 hmac.compare_digest로 시간 차이를 줄임
- 평문 비밀번호는 저장하지도 로그에 남기지도 않음
"""
import hashlib
import hmac
import secrets

N, R, P = 2 ** 14, 8, 1      # 약 16MB 메모리, 수십 ms
DKLEN = 32
SALT_BYTES = 16
SCHEME = "scrypt"


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=DKLEN, maxmem=64 * 1024 * 1024)


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("빈 비밀번호는 쓸 수 없습니다")
    salt = secrets.token_bytes(SALT_BYTES)
    return f"{SCHEME}${N}${R}${P}${salt.hex()}${_derive(password, salt, N, R, P).hex()}"


def verify_password(password: str, stored: str) -> bool:
    """형식이 틀린 해시도 예외 없이 False"""
    try:
        scheme, n, r, p, salt_hex, hash_hex = stored.split("$")
        if scheme != SCHEME:
            return False
        actual = _derive(password, bytes.fromhex(salt_hex), int(n), int(r), int(p))
        return hmac.compare_digest(actual, bytes.fromhex(hash_hex))
    except (ValueError, TypeError, AttributeError):
        return False


# 없는 학번으로 로그인할 때도 같은 시간만큼 해시 계산을 하려고 쓰는 값 (학번 존재 여부를 응답 시간으로 알 수 없게)
DUMMY_HASH = hash_password(secrets.token_hex(8))
