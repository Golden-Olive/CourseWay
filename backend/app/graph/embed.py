import json
import os
import sys
import time
from hashlib import sha1

import numpy as np

from .config import BACKEND_DIR, GRAPH_DIR
from .io_utils import read_jsonl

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


# .env(또는 환경변수)의 EMBED_MODEL에서 읽음. 모델마다 출력 폴더가 따로 생기고, 비어 있어도 import는 되며 실행 시점에 안내 후 종료
EMBED_MODEL = load_env_value("EMBED_MODEL")

CHUNKS_PATH = GRAPH_DIR / "work" / "chunks.jsonl"
OUT_DIR = GRAPH_DIR / "work" / "embeddings" / (EMBED_MODEL or "_unset")
IDS_PATH = OUT_DIR / "ids.jsonl"
VEC_PATH = OUT_DIR / "vectors.npy"

BATCH_SIZE = 100
MAX_BATCH_TOKENS = 250_000       # 요청 하나당 총 토큰 제한(API 한도 300k보다 작게)
MAX_TEXT_TOKENS = 8191           # 글 하나의 토큰 제한
SAVE_EVERY_BATCHES = 50
MAX_RETRIES = 6


def load_api_key():
    """OPENAI_API_KEY를 환경변수나 .env에서 읽어 온다."""
    return load_env_value("OPENAI_API_KEY")


def require_embed_model():
    """EMBED_MODEL이 비어 있으면 .env에 적으라고 안내하고 종료한다."""
    if not EMBED_MODEL:
        print("EMBED_MODEL이 없습니다. backend/.env(또는 루트 .env)에 EMBED_MODEL=모델이름 한 줄을 넣어 주세요.")
        sys.exit(1)


def make_tokenizer():
    """tiktoken이 있으면 토큰 단위 인코더를, 없으면 None을 돌려준다."""
    try:
        import tiktoken
        return tiktoken.get_encoding("cl100k_base")
    except Exception:
        return None


def clip_text(text, enc):
    """글이 토큰 제한을 넘으면 잘라서 돌려주고, 토큰 수도 함께 돌려준다(tiktoken 없으면 글자 수로 보수적 추정)."""
    if enc is None:
        limit = MAX_TEXT_TOKENS // 3
        text = text[:limit]
        return text, len(text) * 3 if len(text) > 0 else 0
    tokens = enc.encode(text, disallowed_special=())
    if len(tokens) > MAX_TEXT_TOKENS:
        tokens = tokens[:MAX_TEXT_TOKENS]
        text = enc.decode(tokens)
    return text, len(tokens)


def text_hash(text):
    """글이 바뀌었는지 알아보기 위한 해시를 만든다."""
    return sha1(text.encode("utf-8")).hexdigest()


def load_existing():
    """이미 저장된 chunk_id→(해시, 벡터)를 읽어 온다(ids와 벡터 개수가 어긋나면 짧은 쪽에 맞춤)."""
    if not (IDS_PATH.exists() and VEC_PATH.exists()):
        return {}
    rows = list(read_jsonl(IDS_PATH))
    vecs = np.load(VEC_PATH)
    n = min(len(rows), len(vecs))
    return {rows[i]["chunk_id"]: (rows[i]["hash"], vecs[i]) for i in range(n)}


def save_all(done):
    """지금까지의 chunk_id 목록과 벡터를 임시 파일에 쓴 뒤 바꿔치기해서 안전하게 저장한다."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ids = list(done)
    tmp_ids, tmp_vec = IDS_PATH.with_name("ids.tmp"), VEC_PATH.with_name("vectors.tmp.npy")
    with open(tmp_vec, "wb") as f:
        np.save(f, np.vstack([done[i][1] for i in ids]).astype(np.float32))
    with open(tmp_ids, "w", encoding="utf-8", newline="\n") as f:
        for i in ids:
            f.write(json.dumps({"chunk_id": i, "hash": done[i][0]}, ensure_ascii=False) + "\n")
    os.replace(tmp_vec, VEC_PATH)
    os.replace(tmp_ids, IDS_PATH)


def embed_batch(client, texts, retry_errors):
    """글 묶음을 임베딩하되 속도 제한·일시 오류는 점점 길게 기다리며 다시 시도한다."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            res = client.embeddings.create(model=EMBED_MODEL, input=texts)
            return [d.embedding for d in sorted(res.data, key=lambda d: d.index)]
        except retry_errors as e:
            if attempt == MAX_RETRIES:
                raise
            wait = min(60, 2 ** (attempt + 1))
            print(f"  일시 오류({type(e).__name__}), {wait}초 후 재시도 {attempt + 1}/{MAX_RETRIES}", flush=True)
            time.sleep(wait)


def make_batches(items):
    """(chunk_id, 글, 토큰수, 해시) 목록을 개수·토큰 합 제한에 맞게 묶음으로 나눈다."""
    batch, tokens = [], 0
    for it in items:
        if batch and (len(batch) >= BATCH_SIZE or tokens + it[2] > MAX_BATCH_TOKENS):
            yield batch
            batch, tokens = [], 0
        batch.append(it)
        tokens += it[2]
    if batch:
        yield batch


def main():
    """chunks.jsonl을 읽어 아직 없거나 바뀐 조각만 임베딩하고 주기적으로 저장한다."""
    require_embed_model()
    key = load_api_key()
    if not key:
        print("OPENAI_API_KEY가 없습니다. 환경변수로 설정하거나 backend/.env(또는 루트 .env)에 "
              "OPENAI_API_KEY=... 한 줄을 넣어 주세요.")
        sys.exit(1)
    try:
        import openai
    except ImportError:
        print("openai 패키지가 없습니다. pip install openai numpy (tiktoken은 선택)")
        sys.exit(1)
    client = openai.OpenAI(api_key=key)
    retry_errors = tuple(getattr(openai, n) for n in
                         ("RateLimitError", "APIConnectionError", "APITimeoutError", "InternalServerError")
                         if hasattr(openai, n))

    enc = make_tokenizer()
    if enc is None:
        print("tiktoken이 없어 글자 수로 대략 잘라 씁니다(설치하면 정확해집니다: pip install tiktoken).")
    done = load_existing()
    todo, blank, clipped = [], 0, 0
    for c in read_jsonl(CHUNKS_PATH):
        text, n_tok = clip_text(c["text"], enc)
        if not text.strip():
            blank += 1
            continue
        clipped += text != c["text"]
        h = text_hash(text)
        if c["chunk_id"] in done and done[c["chunk_id"]][0] == h:
            continue
        todo.append((c["chunk_id"], text, n_tok, h))
    print(f"모델 {EMBED_MODEL}: 이미 완료 {len(done)}개, 이번에 할 것 {len(todo)}개 "
          f"(빈 글 제외 {blank}, 길어서 자름 {clipped})")

    processed = 0
    try:
        for b_no, batch in enumerate(make_batches(todo), 1):
            vectors = embed_batch(client, [it[1] for it in batch], retry_errors)
            for it, v in zip(batch, vectors):
                done[it[0]] = (it[3], np.asarray(v, dtype=np.float32))
            processed += len(batch)
            print(f"진행 {processed}/{len(todo)}", flush=True)
            if b_no % SAVE_EVERY_BATCHES == 0:
                save_all(done)
                print("  중간 저장 완료", flush=True)
    finally:
        if processed and done:
            save_all(done)
    print(f"끝: 저장된 벡터 {len(done)}개 → {OUT_DIR}")


if __name__ == "__main__":
    main()
