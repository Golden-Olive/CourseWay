"""과목마다 주 분야(상위 분야) 하나를 LLM으로 붙여 course_field_primary 엣지를 만든다. OpenAI 호출 비용이 든다.

- 분야 목록은 build_fields가 만든 field 노드(input/fields/field_top.csv)에서 읽는다. 코드에 분야 이름이 없다.
- 판단 결과는 work/field_cache.jsonl에 배치마다 이어 쓴다(중단 후 같은 명령으로 이어서 함).
  캐시 키는 (과목, 모델, 프롬프트 버전, 분야 목록 해시)라서 분야 목록이나 정의를 고치면 자동으로 새로 판단한다.
- input/fields/field_override.csv에 사람이 확정한 과목 분야가 있으면 LLM 호출 없이 그 값이 우선한다.
- 실행 전에 --dry-run으로 호출 수와 토큰을 확인한다(새로 호출할 과목이 없으면 종료 코드 3).

실행(backend/ 에서):
  python -m app.graph.assign_fields --dry-run                 # 호출 수·토큰만 출력
  python -m app.graph.assign_fields --sample-size 40          # 시험: 시드 42로 고른 40과목만(_test 파일에 저장)
  python -m app.graph.assign_fields --courses A B C           # 지정한 과목만(_test 파일에 저장)
  python -m app.graph.assign_fields                           # 전체 과목
"""
import argparse
import csv
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict

from app.helpers.config import (COURSES_JSON, EDGE_SCHEMAS, EDGES_DIR, FIELD_DRAFT_CSV, FIELD_OVERRIDE_CSV, NODES_DIR,
                                REPORTS_DIR, course_field_primary_path, field_cache_path)
from app.helpers.env import get_api_key, llm_params, require_judge_model
from app.repositories.graph_files import read_course_groups
from .build_courses import pick_plan
from .io_utils import check_rows, iter_csv, read_rows, write_rows
from .make_chunks import is_empty_topic

PROMPT_VERSION = "f1"       # 프롬프트나 입력 구성을 고치면 올려서 다시 판단하게 함
TEMPERATURE = 0
BATCH_SIZE = 8              # 한 번의 호출에 보내는 과목 수
OVERVIEW_CHARS = 300        # 개요는 앞 300자만
MAX_TOPICS = 8              # 의미 있는 주차 주제 앞 8개
TOPIC_CHARS = 50            # 주제는 첫 줄 앞 50자만
MAX_TRACKS = 3
MAX_RETRIES = 5             # 속도 제한·일시 오류 재시도 횟수
MAX_BATCH_RETRIES = 2       # JSON 오류·번호 누락·없는 분야 id가 나왔을 때 배치 재시도 횟수
MAX_SHARE = 0.25            # 한 분야가 전체의 이 비율을 넘으면 경고
SAMPLE_SEED = 42
OUT_TOKENS_PER_COURSE = 90  # dry-run 출력 토큰 추정치
SKIP_EXIT_CODE = 3          # 새로 호출할 과목이 없음(dry-run) 또는 입력이 없음
CONF_RANK = {"하": 0, "중": 1, "상": 2}
OVERRIDE_COLUMNS = ("내 선택(분야 id)", "내 선택", "분야_id", "field_id")

SYSTEM_TEMPLATE = """너는 대학 교과목을 분야로 분류한다. 아래 분야 목록에서 과목마다 주 분야를 정확히 하나 고른다.

[분야 목록]
{field_list}

규칙:
- primary_id는 반드시 위 목록의 id 하나다. 모든 과목은 정확히 하나의 주 분야에 속한다.
- 과목이 무엇을 가르치는지(과목명, 개요, 주차 주제)로 판단한다. 개설 학과와 트랙은 보조 단서이고, 가르치는 내용과 다르면 내용을 따른다.
- 캡스톤디자인, 종합설계, 프로젝트, 인턴십처럼 주제가 소속 트랙에 따라 정해지는 과목은 그 트랙이 다루는 분야로 한다.
- 교양 과목도 내용에 맞는 분야로 배정한다(예: 파이썬 교양은 프로그래밍 분야, 영어 회화는 어학 분야).
- second_id는 다른 분야에도 크게 걸칠 때만 그 id를 쓰고, 아니면 빈 문자열이다. 주 분야와 같은 id를 쓰지 않는다.
- confidence: 상은 과목명만 봐도 분야가 분명할 때, 중은 두 분야 이상에 걸치거나 개요를 봐야 정할 수 있을 때, 하는 어느 분야에도 어색하거나 근거가 약할 때다.
- reason은 과목에 나온 말을 써서 판단 근거를 한 문장(60자 이내)으로 쓴다. 과목에 없는 내용을 지어내지 않는다.
- 번호는 이번 목록의 [번호]이고, 모든 번호를 빠짐없이 한 번씩 답하며 code는 그 과목의 코드를 그대로 쓴다."""


def build_response_format(field_ids):
    """분야 id를 enum으로 고정한 구조화 출력 형식을 만든다(목록 밖 id가 나올 수 없게 함)."""
    ids = list(field_ids)
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "field_assignments", "strict": True,
            "schema": {
                "type": "object", "additionalProperties": False, "required": ["results"],
                "properties": {"results": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["idx", "code", "primary_id", "second_id", "confidence", "reason"],
                    "properties": {
                        "idx": {"type": "integer"}, "code": {"type": "string"},
                        "primary_id": {"type": "string", "enum": ids},
                        "second_id": {"type": "string", "enum": ids + [""]},
                        "confidence": {"type": "string", "enum": ["상", "중", "하"]},
                        "reason": {"type": "string"},
                    },
                }}},
            },
        },
    }


def fields_hash(fields):
    """분야 목록(id, 이름, 정의)의 해시. 목록이나 정의가 바뀌면 캐시가 새로 판단되게 한다."""
    payload = json.dumps([[f["field_id"], f["name"], f["description"]] for f in fields], ensure_ascii=False)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:10]


def system_prompt(fields):
    """분야 목록을 넣은 시스템 프롬프트."""
    lines = [f"- {f['field_id']} {f['name']}: {f['description']}" for f in fields]
    return SYSTEM_TEMPLATE.format(field_list="\n".join(lines))


def clip(text, n):
    """공백·줄바꿈을 한 칸으로 줄이고 앞 n글자만 남긴다."""
    return re.sub(r"\s+", " ", text or "").strip()[:n]


def course_block(i, code, course, dept, tracks):
    """과목 하나를 프롬프트에 넣을 글로 만든다(과목명, 소속, 개요 앞부분, 의미 있는 주차 주제)."""
    names = sorted({t["name"] for t in tracks})[:MAX_TRACKS]
    kind = "교양" if tracks and all(t["category"] == "교양" for t in tracks) else "전공"
    topics = []
    for t in course["weekly_topics"]:
        if not is_empty_topic(t):
            first = clip((t or "").strip().splitlines()[0], TOPIC_CHARS)
            if first and first not in topics:
                topics.append(first)
        if len(topics) == MAX_TOPICS:
            break
    return (f"[{i}] 코드: {code}\n과목명: {course['name']}\n개설: {dept or '-'} / 구분: {kind} / 트랙: {', '.join(names) or '-'}\n"
            f"개요: {clip(course['overview'], OVERVIEW_CHARS) or '-'}\n주차 주제: {'; '.join(topics) or '-'}")


def user_prompt(blocks):
    return "다음 과목들을 분류하라.\n\n" + "\n\n".join(blocks)


# ---- 캐시 ----

def read_cache_lines(path):
    """캐시 jsonl을 읽는다. 쓰다 끊겨 깨진 줄은 건너뛴다."""
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def load_cache(path, model, fhash):
    """현재 모델·프롬프트 버전·분야 목록 해시로 판단이 끝난 과목 기록을 읽는다(나중 줄이 우선)."""
    done = {}
    for r in read_cache_lines(path):
        if (r.get("model") == model and r.get("prompt_version") == PROMPT_VERSION
                and r.get("fields_hash") == fhash and r.get("status") == "assigned"):
            done[r["course_code"]] = r
    return done


def append_cache(path, rows):
    """판단 기록을 캐시 끝에 바로 이어 쓴다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


# ---- LLM 호출 ----

def validate_results(results, codes, field_ids):
    """번호·과목코드·분야 id를 검사하고 번호순 dict로 돌려준다. 문제가 있으면 ValueError."""
    by_idx = {int(r["idx"]): r for r in results}
    n = len(codes)
    if len(results) != n or set(by_idx) != set(range(1, n + 1)):
        raise ValueError("과목 번호 누락/중복")
    for i, code in enumerate(codes, 1):
        r = by_idx[i]
        if (r["code"] or "").strip() != code:
            raise ValueError(f"과목코드 불일치(번호 {i})")
        if r["primary_id"] not in field_ids:
            raise ValueError(f"없는 분야 id(번호 {i}): {r['primary_id']}")
        if r["second_id"] and r["second_id"] not in field_ids:
            raise ValueError(f"없는 2순위 id(번호 {i}): {r['second_id']}")
        if r["second_id"] == r["primary_id"]:
            r["second_id"] = ""
        if r["confidence"] not in CONF_RANK:
            raise ValueError(f"신뢰도 오류(번호 {i})")
    return by_idx


def call_llm(client, model, system, response_format, prompt, errs, usage):
    """LLM을 한 번 호출한다(일시 오류는 대기 후 재시도). 응답 results 목록을 돌려준다."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            res = client.chat.completions.create(
                model=model, **llm_params(model, TEMPERATURE), response_format=response_format,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
            break
        except errs["retry"] as e:
            if attempt == MAX_RETRIES:
                raise
            wait = min(60, 2 ** (attempt + 1))
            print(f"  일시 오류({type(e).__name__}), {wait}초 후 재시도 {attempt + 1}/{MAX_RETRIES}", flush=True)
            time.sleep(wait)
    if getattr(res, "usage", None):
        usage["in"] += res.usage.prompt_tokens
        usage["out"] += res.usage.completion_tokens
    return json.loads(res.choices[0].message.content)["results"]


def assign_batch(client, model, system, response_format, field_ids, codes, blocks, errs, usage):
    """한 배치를 분류한다. 검증에 실패하면 MAX_BATCH_RETRIES번까지 다시 부르고, 끝내 실패하면 None."""
    for attempt in range(MAX_BATCH_RETRIES + 1):
        try:
            results = call_llm(client, model, system, response_format, user_prompt(blocks), errs, usage)
            return validate_results(results, codes, field_ids)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
            print(f"  배치 검증 실패({e}), 시도 {attempt + 1}/{MAX_BATCH_RETRIES + 1}", flush=True)
    return None


# ---- 입력 ----

def load_overrides(valid_ids):
    """field_override.csv(사람이 확정한 과목 분야)를 {과목코드: 분야 id}로 읽는다. 없으면 빈 dict."""
    out = {}
    if not FIELD_OVERRIDE_CSV.exists():
        return out
    for i, r in enumerate(iter_csv(FIELD_OVERRIDE_CSV), 2):
        code = (r.get("과목코드") or "").strip()
        val = next((v for v in ((r.get(c) or "").strip() for c in OVERRIDE_COLUMNS) if v), "")
        if not code or not val:
            continue
        if val not in valid_ids:
            raise ValueError(f"{FIELD_OVERRIDE_CSV.name} {i}행: 없는 분야 id {val} (과목 {code})")
        out[code] = val
    return out


def load_draft(valid_ids):
    """(선택) 정확도 비교용 초안 CSV를 {과목코드: 분야 id}로 읽는다. 내 선택이 있으면 그 값이 정답이다."""
    out = {}
    if not FIELD_DRAFT_CSV.exists():
        return out
    for r in iter_csv(FIELD_DRAFT_CSV):
        code = (r.get("과목코드") or "").strip()
        val = (r.get("내 선택(분야 id)") or "").strip() or (r.get("주분야_id") or "").strip()
        if code and val in valid_ids:
            out[code] = val
    return out


def load_context():
    """field·course 노드와 과목별 트랙·교양·외부 묶음, 개설 학과를 읽는다. 필요한 파일이 없으면 안내하고 종료."""
    for p in (NODES_DIR / "field.parquet", NODES_DIR / "course.parquet", NODES_DIR / "track.parquet",
              EDGES_DIR / "course_track.parquet"):
        if not p.exists():
            print(f"{p} 가 없습니다. build_fields와 build_courses를 먼저 실행하세요(분야 목록 CSV: input/fields/field_top.csv).")
            sys.exit(SKIP_EXIT_CODE)
    fields = read_rows(NODES_DIR / "field.parquet")
    courses = {c["course_code"]: c for c in read_rows(NODES_DIR / "course.parquet")}
    groups, memberships = read_course_groups(NODES_DIR, EDGES_DIR)
    by_code = {g["code"]: g for g in groups}
    tracks = defaultdict(list)
    for e in memberships:
        tracks[e["src"]].append(by_code[e["dst"]])
    with open(COURSES_JSON, encoding="utf-8") as f:
        raw = json.load(f)
    dept = {c["kwamokcode"].strip(): (pick_plan(c["plans"]).get("department") or "").strip()
            for c in raw if c.get("plans")}
    return fields, courses, tracks, dept


def pick_scope(courses, args):
    """처리할 과목코드 목록을 정한다(--courses > --sample-size > 전체)."""
    codes = sorted(courses)
    if args.courses:
        bad = [c for c in args.courses if c not in courses]
        if bad:
            print(f"없는 과목코드: {bad}")
            sys.exit(1)
        return list(dict.fromkeys(args.courses)), True
    if args.sample_size:
        return sorted(random.Random(SAMPLE_SEED).sample(codes, min(args.sample_size, len(codes)))), True
    return codes, False


def estimate_tokens(text):
    """입력 토큰 수를 tiktoken으로, 없으면 글자 수로 대략 센다."""
    try:
        import tiktoken
        return len(tiktoken.get_encoding("o200k_base").encode(text, disallowed_special=()))
    except Exception:
        return len(text)


# ---- 결과 만들기·검증·리포트 ----

def build_edges(scope, overrides, cache, model):
    """과목별 최종 분야를 정한다(사람 확정 > LLM). 아직 판단이 없는 과목은 missing에 담는다."""
    edges, missing = [], []
    for code in scope:
        if code in overrides:
            edges.append({"src": code, "dst": overrides[code], "second_choice": "", "confidence": "상",
                          "reason": "사람이 확정", "source": "human", "model": "", "prompt_version": ""})
        elif code in cache:
            r = cache[code]
            edges.append({"src": code, "dst": r["primary_id"], "second_choice": r["second_id"],
                          "confidence": r["confidence"], "reason": r["reason"], "source": "llm",
                          "model": model, "prompt_version": PROMPT_VERSION})
        else:
            missing.append(code)
    return edges, missing


def check_result(edges, missing, scope, field_ids, full):
    """소속 없는 과목 0개, 과목당 정확히 1개, 분야 쏠림을 검사해 출력한다. 오류가 있으면 True를 돌려준다."""
    err = False
    codes = [e["src"] for e in edges]
    dup = [c for c, n in Counter(codes).items() if n > 1]
    bad = [e["src"] for e in edges if e["dst"] not in field_ids]
    if missing:
        print(f"[오류] 분야가 없는 과목 {len(missing)}개: {missing[:20]}{' …' if len(missing) > 20 else ''}")
        err = True
    if dup or bad:
        print(f"[오류] 중복 소속 {dup[:10]}, 없는 분야 id {bad[:10]}")
        err = True
    cnt = Counter(e["dst"] for e in edges)
    n = len(edges) or 1
    print("분야별 과목 수:", {k: cnt[k] for k in sorted(cnt)})
    for k, v in sorted(cnt.items()):
        if full and v / n > MAX_SHARE:
            print(f"[경고] {k}가 전체의 {v / n:.0%}로 {MAX_SHARE:.0%}를 넘음")
    if full:
        empty = sorted(field_ids - set(cnt))
        if empty:
            print(f"[경고] 과목이 하나도 없는 분야: {empty}")
    if not err:
        print(f"소속 없는 과목 0개, 과목당 정확히 1개 확인 ({len(edges)}과목)")
    return err


def compare_draft(edges, draft, field_ids):
    """초안과의 일치율(전체·신뢰도별)을 출력하고 혼동표를 저장한다. 초안은 정답이 아니라 비교 기준이다."""
    rows = [e for e in edges if e["source"] == "llm" and e["src"] in draft]
    if not rows:
        return
    ok = sum(e["dst"] == draft[e["src"]] for e in rows)
    print(f"초안 일치율 {ok}/{len(rows)} ({ok / len(rows):.1%})  ※ 초안은 정답이 아니라 비교 기준")
    for conf in ("상", "중", "하"):
        sub = [e for e in rows if e["confidence"] == conf]
        if sub:
            k = sum(e["dst"] == draft[e["src"]] for e in sub)
            print(f"  신뢰도 {conf}: {k}/{len(sub)} ({k / len(sub):.1%})")
    ids = sorted(field_ids)
    mat = Counter((draft[e["src"]], e["dst"]) for e in rows)
    path = REPORTS_DIR / "field_confusion.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["초안\\LLM"] + ids)
        for g in ids:
            w.writerow([g] + [mat.get((g, p), 0) for p in ids])
    print(f"혼동표 → {path}")


def write_review(edges, courses, tracks, dept, fields, draft, subset):
    """사람이 확인할 과목(신뢰도 하·중, 2순위 있음, 초안과 다름)을 확인표 CSV로 저장한다."""
    name = {f["field_id"]: f["name"] for f in fields}
    rows = []
    for e in edges:
        if e["source"] == "human":
            continue
        d = draft.get(e["src"], "")
        diff = bool(d) and d != e["dst"]
        if e["confidence"] != "상" or e["second_choice"] or diff:
            c = courses[e["src"]]
            tr = ", ".join(sorted({t["name"] for t in tracks[e["src"]]})[:MAX_TRACKS])
            rows.append((not diff, CONF_RANK[e["confidence"]], e["src"],
                         [e["src"], c["name"], f"{dept.get(e['src'], '')} · {tr}", e["dst"], name[e["dst"]],
                          e["second_choice"], name.get(e["second_choice"], ""), e["confidence"], e["reason"],
                          d, "다름" if diff else "", ""]))
    rows.sort()
    path = REPORTS_DIR / ("field_review_test.csv" if subset else "field_review.csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["과목코드", "과목명", "학과·트랙", "LLM 주분야_id", "LLM 주 분야", "2순위_id", "2순위", "신뢰도", "이유",
                    "초안_id", "초안과 다름", "내 선택(분야 id)"])
        w.writerows(r[3] for r in rows)
    print(f"확인표 {len(rows)}과목 → {path} (내 선택(분야 id) 칸에 적어 field_override.csv로 저장하면 다음 실행에서 반영)")


def main():
    ap = argparse.ArgumentParser(description="과목마다 주 분야를 LLM으로 붙인다(비용 발생, --dry-run으로 먼저 확인)")
    ap.add_argument("--dry-run", action="store_true", help="호출 없이 호출 수와 토큰 대략치만 출력(새로 호출할 게 없으면 종료 코드 3)")
    ap.add_argument("--sample-size", type=int, metavar="N", help="시드 42로 고른 N과목만 처리(결과는 _test 파일)")
    ap.add_argument("--courses", nargs="+", metavar="과목코드", help="지정한 과목만 처리(결과는 _test 파일)")
    args = ap.parse_args()
    if args.sample_size is not None and args.sample_size < 1:
        ap.error("--sample-size는 1 이상이어야 합니다.")
    model = require_judge_model()

    fields, courses, tracks, dept = load_context()
    field_ids = {f["field_id"] for f in fields}
    fhash = fields_hash(fields)
    scope, subset = pick_scope(courses, args)
    overrides = load_overrides(field_ids)
    cache = load_cache(field_cache_path(), model, fhash)
    pending = [c for c in scope if c not in overrides and c not in cache]
    batches = [pending[i:i + BATCH_SIZE] for i in range(0, len(pending), BATCH_SIZE)]
    print(f"모델 {model}, 프롬프트 {PROMPT_VERSION}, 분야 {len(fields)}개(해시 {fhash}): 대상 {len(scope)}과목"
          f"{' (일부만)' if subset else ''}, 사람 확정 {sum(c in overrides for c in scope)}, "
          f"캐시 {sum(c in cache for c in scope if c not in overrides)}, 새로 판단 {len(pending)}과목")

    system = system_prompt(fields)
    blocks_of = lambda b: [course_block(i, c, courses[c], dept.get(c, ""), tracks[c]) for i, c in enumerate(b, 1)]
    if args.dry_run:
        tok = sum(estimate_tokens(system + user_prompt(blocks_of(b))) for b in batches)
        print(f"[dry-run] 호출 {len(batches)}번(배치 {BATCH_SIZE}과목씩), 입력 토큰 대략 {tok:,}, "
              f"출력 토큰 대략 {len(pending) * OUT_TOKENS_PER_COURSE:,} (실제 호출 안 함)")
        sys.exit(0 if pending else SKIP_EXIT_CODE)

    usage, failed = {"in": 0, "out": 0}, []
    if batches:
        key = get_api_key()
        if not key:
            print("OPENAI_API_KEY가 없습니다. 환경변수로 설정하거나 backend/.env(또는 루트 .env)에 OPENAI_API_KEY=... 한 줄을 넣어 주세요.")
            sys.exit(1)
        import openai
        client = openai.OpenAI(api_key=key)
        errs = {"retry": tuple(getattr(openai, n) for n in
                               ("RateLimitError", "APIConnectionError", "APITimeoutError", "InternalServerError")
                               if hasattr(openai, n))}
        fatal = tuple(getattr(openai, n) for n in ("AuthenticationError", "PermissionDeniedError") if hasattr(openai, n))
        run_batches(client, model, system, build_response_format(field_ids), field_ids, fhash, batches, blocks_of,
                    cache, errs, fatal, usage, failed)

    edges, missing = build_edges(scope, overrides, cache, model)
    edges = check_rows(edges, EDGE_SCHEMAS["course_field_primary"], "edge:course_field_primary")
    out = course_field_primary_path(subset)
    if missing and not subset:   # 전체 모드에서 빠진 과목이 있으면 일부만 담긴 파일로 기존 결과를 덮어쓰지 않는다
        print(f"엣지 파일을 저장하지 않았습니다(빠진 과목 {len(missing)}개). 같은 명령을 다시 실행하면 빠진 과목만 다시 판단합니다.")
    else:
        write_rows(out, edges, EDGE_SCHEMAS["course_field_primary"]["types"])
        print(f"엣지 {len(edges)}개 → {out}")
    err = check_result(edges, missing, scope, field_ids, full=not subset)
    draft = load_draft(field_ids)
    compare_draft(edges, draft, field_ids)
    write_review(edges, courses, tracks, dept, fields, draft, subset)
    if usage["in"] or usage["out"]:
        print(f"사용 토큰: 입력 {usage['in']:,} + 출력 {usage['out']:,} = {usage['in'] + usage['out']:,}")
    if failed:
        print(f"실패한 배치의 과목 {len(failed)}개(다음 실행에서 다시 판단): {failed}")
    if err:
        sys.exit(1)


def run_batches(client, model, system, response_format, field_ids, fhash, batches, blocks_of, cache, errs, fatal, usage, failed):
    """배치를 차례로 호출하고, 끝날 때마다 캐시에 바로 이어 쓴다."""
    path = field_cache_path()
    for n, batch in enumerate(batches, 1):
        try:
            answers = assign_batch(client, model, system, response_format, field_ids, batch, blocks_of(batch), errs, usage)
        except fatal as e:
            print(f"인증/권한 오류로 중단합니다: {type(e).__name__}")
            sys.exit(1)
        except Exception as e:   # 이 배치만 실패(BadRequest 등)
            print(f"  배치 {n} 실패: {type(e).__name__}", flush=True)
            answers = None
        if not answers:
            failed.extend(batch)
            continue
        rows = []
        for i, code in enumerate(batch, 1):
            a = answers[i]
            row = {"course_code": code, "model": model, "prompt_version": PROMPT_VERSION, "fields_hash": fhash,
                   "status": "assigned", "primary_id": a["primary_id"], "second_id": a["second_id"],
                   "confidence": a["confidence"], "reason": a["reason"]}
            rows.append(row)
            cache[code] = row
        append_cache(path, rows)
        print(f"진행 배치 {n}/{len(batches)} ({len(batch)}과목)", flush=True)


if __name__ == "__main__":
    main()
