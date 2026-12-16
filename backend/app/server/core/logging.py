"""서버 로그 설정

- app 패키지(app.crag, app.batch, app.server)의 INFO 로그를 서버 터미널에 출력
- uvicorn으로 서버를 켜면 CRAG 단계별 진행([1] 그래프 검색 ~ [4] 답변 생성)이 그대로 보임
- 외부 라이브러리 로그(httpx의 HTTP Request 등)는 출력하지 않음
"""
import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    app_logger = logging.getLogger("app")
    if app_logger.handlers:          # 이미 설정돼 있으면 중복으로 붙이지 않음
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    app_logger.addHandler(handler)
    app_logger.setLevel(level)
    app_logger.propagate = False
