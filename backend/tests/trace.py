"""테스트 출력 도우미: 입력 데이터와 파이프라인 내부 단계를 화면에 보여줌

- TraceTestCase를 상속한 테스트는 실행될 때마다
    1. 테스트 이름과 설명(docstring 첫 줄)
    2. show()로 넘긴 입력 데이터
    3. app 코드가 남기는 단계별 로그 ([1] 그래프 검색, [변환], [API 1] 등)
  를 순서대로 출력함
- 출력 끄기: 환경변수 TEST_TRACE=0
    Git Bash:  TEST_TRACE=0 python -m unittest discover tests
"""
import json
import logging
import os
import sys
import unittest
from dataclasses import asdict, is_dataclass
from enum import Enum

TRACE = os.getenv("TEST_TRACE", "1") != "0"
_configured = False


# ======================================================================
# app 로거(app.crag, app.batch, app.server)를 화면에 출력하도록 연결 (1번만)
# ======================================================================
def _enable_app_logs() -> None:
    global _configured
    if _configured:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("  │ %(message)s"))
    app_logger = logging.getLogger("app")
    app_logger.handlers.clear()       # 서버 로그 설정(app.main)과 겹치지 않게 테스트용으로 교체
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO if TRACE else logging.WARNING)
    app_logger.propagate = False
    _configured = True


# ======================================================================
# 출력용 변환 (dataclass, Enum, 리스트, 딕셔너리를 읽기 좋게)
# ======================================================================
def _plain(obj):
    if isinstance(obj, Enum):
        return obj.value
    if is_dataclass(obj):
        return {k: _plain(v) for k, v in asdict(obj).items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    return obj


def _pretty(obj) -> str:
    """짧으면 한 줄, 길면 항목마다 한 줄씩"""
    plain = _plain(obj)

    def compact(v):
        return json.dumps(v, ensure_ascii=False, default=str)

    if len(compact(plain)) <= 90:
        return compact(plain)
    if isinstance(plain, dict):
        return "\n".join(f"{k}: {compact(v)}" for k, v in plain.items())
    if isinstance(plain, list):
        return "\n".join(f"- {compact(v)}" for v in plain)
    return compact(plain)


def _print(text: str = "") -> None:
    print(text, flush=True)   # unittest의 점(.) 출력과 순서가 섞이지 않게 바로 출력


class TraceTestCase(unittest.TestCase):
    # ------------------------------------------------------------------
    # 테스트 시작: 이름과 설명 출력
    # ------------------------------------------------------------------
    def setUp(self):
        _enable_app_logs()
        if TRACE:
            _print(f"\n┌{'─' * 68}")
            _print(f"│ ▶ {type(self).__name__}.{self._testMethodName}")
            if self.shortDescription():
                _print(f"│   {self.shortDescription()}")
            _print(f"├{'─' * 68}")

    # ------------------------------------------------------------------
    # 테스트 끝: 구분선
    # ------------------------------------------------------------------
    def tearDown(self):
        if TRACE:
            _print(f"└{'─' * 68}")

    # ------------------------------------------------------------------
    # 입력 데이터 출력
    # ------------------------------------------------------------------
    def show(self, title: str, data=None) -> None:
        if not TRACE:
            return
        _print(f"  │ [입력] {title}")
        if data is not None:
            for line in _pretty(data).splitlines():
                _print(f"  │   {line}")

    # ------------------------------------------------------------------
    # 결과 데이터 출력 (검증 직전 값)
    # ------------------------------------------------------------------
    def result(self, title: str, data=None) -> None:
        if not TRACE:
            return
        _print(f"  │ [결과] {title}")
        if data is not None:
            for line in _pretty(data).splitlines():
                _print(f"  │   {line}")
