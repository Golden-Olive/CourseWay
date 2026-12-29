"""환경변수와 .env 읽기. 모델 이름과 API 키는 import 때가 아니라 호출할 때 읽는다."""
import os
import sys

from .config import BACKEND_DIR

ENV_PATHS = [BACKEND_DIR / ".env", BACKEND_DIR.parent / ".env"]


def load_env_value(name):
    """환경변수 name을 먼저 보고, 없으면 backend/.env, 루트/.env 순으로 직접 읽어 온다(없으면 빈 문자열)."""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    for path in ENV_PATHS:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line.startswith("export "):
                line = line[7:].strip()
            if line.startswith(name) and "=" in line and line.split("=", 1)[0].strip() == name:
                raw = line.split("=", 1)[1].strip()
                if raw[:1] in "'\"" and raw[-1:] == raw[:1] and len(raw) >= 2:
                    raw = raw[1:-1]
                else:
                    raw = raw.split(" #")[0].strip()
                if raw:
                    return raw
    return ""


def get_embed_model():
    """EMBED_MODEL 값을 돌려준다(없으면 빈 문자열)."""
    return load_env_value("EMBED_MODEL")


def get_judge_model():
    """JUDGE_MODEL 값을 돌려준다(없으면 빈 문자열). 바꾸면 judge 캐시 키가 달라져 새로 판단한다."""
    return load_env_value("JUDGE_MODEL")


def llm_params(model, temperature=0):
    """모델별 샘플링·추론 설정. gpt-6-luna는 추론 강도(.env의 JUDGE_EFFORT, 없으면 medium)를 보내고 temperature는 보내지 않는다.
    다른 모델은 temperature만 보낸다. 주의: 판단 캐시 키에는 추론 강도가 없으므로 강도를 바꿔 다시 돌리려면 해당 모델 캐시 줄을 빼야 한다."""
    if model.startswith("gpt-6-luna"):
        return {"reasoning_effort": load_env_value("JUDGE_EFFORT") or "medium"}
    return {"temperature": temperature}


def get_api_key():
    """OPENAI_API_KEY를 환경변수나 .env에서 읽어 온다."""
    return load_env_value("OPENAI_API_KEY")


def require_embed_model():
    """EMBED_MODEL이 비어 있으면 .env에 적으라고 안내하고 종료하고, 있으면 그 값을 돌려준다."""
    model = get_embed_model()
    if not model:
        print("EMBED_MODEL이 없습니다. backend/.env(또는 루트 .env)에 EMBED_MODEL=모델이름 한 줄을 넣어 주세요.")
        sys.exit(1)
    return model


def require_judge_model():
    """JUDGE_MODEL이 비어 있으면 .env에 적으라고 안내하고 종료하고, 있으면 그 값을 돌려준다."""
    model = get_judge_model()
    if not model:
        print("JUDGE_MODEL이 없습니다. backend/.env(또는 루트 .env)에 JUDGE_MODEL=모델이름 한 줄을 넣어 주세요.")
        sys.exit(1)
    return model
