"""Factory: .env의 DB_* 값으로 SQLAlchemy Engine을 만든다."""
import sys

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from app.helpers.env import load_env_value

DB_KEYS = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")


def create_engine_from_env():
    """DB_* 값이 모두 있으면 MySQL(PyMySQL) Engine을, 하나라도 비어 있으면 안내 후 종료한다."""
    values = {k: load_env_value(k) for k in DB_KEYS}
    missing = [k for k in DB_KEYS if not values[k] and k != "DB_PASSWORD"]
    if missing:
        print(f"DB 설정이 비어 있습니다: {', '.join(missing)}. backend/.env에 값을 넣어 주세요.")
        sys.exit(1)
    url = URL.create(
        "mysql+pymysql",
        username=values["DB_USER"],
        password=values["DB_PASSWORD"] or None,
        host=values["DB_HOST"],
        port=int(values["DB_PORT"]),
        database=values["DB_NAME"],
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, pool_pre_ping=True)
