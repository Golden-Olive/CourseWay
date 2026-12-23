"""실패한 작업만 모으는 로그 (JSON Lines, 한 줄에 실패 1건)

- 파일: 환경변수 FAILURE_LOG (data_pipeline이 실행마다 따로 지정), 없으면 output/logs/failures.jsonl
- 실패가 없으면 파일을 만들지 않음
- 기록에 실패해도 원래 작업은 멈추지 않음
"""
import json
import logging
import os
import threading
from datetime import datetime
from pathlib import Path

from app.helpers.config import BACKEND_DIR

logger = logging.getLogger(__name__)

ENV_NAME = "FAILURE_LOG"
LOG_DIR = Path(BACKEND_DIR) / "output" / "logs"
_lock = threading.Lock()


def log_path() -> Path:
    return Path(os.environ.get(ENV_NAME) or LOG_DIR / "failures.jsonl")


def record_failure(step: str, target: str, error) -> None:
    """step: warm / competency, target: 실패한 대상 (직업·직무·프로그램), error: 예외 또는 이유"""
    detail = f"{type(error).__name__}: {error}" if isinstance(error, BaseException) else str(error)
    row = {"time": datetime.now().isoformat(timespec="seconds"), "step": step, "target": target, "error": detail}
    try:
        path = log_path()
        with _lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as e:
        logger.warning("실패 로그를 쓰지 못함: %s", e)
