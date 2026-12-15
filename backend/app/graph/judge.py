import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict

from .config import EDGES_DIR, GRAPH_DIR, NODES_DIR
from .embed import load_api_key, load_env_value
from .io_utils import check_rows, read_jsonl, write_jsonl

JUDGE_MODEL = load_env_value("JUDGE_MODEL")   # .env에서 읽음, 바꾸면 캐시 키가 달라져 새로 판단함
PROMPT_VERSION = "v1"          # 프롬프트나 FEWSHOT을 고치면 올려서 다시 판단하게 함
TEMPERATURE = 0
MIN_SIM = 0.45                 # 이보다 낮은 후보는 LLM에 보내지 않고, 과목 1위가 이보다 낮으면 과목째 건너뜀
MIN_SCORE_FOR_EDGE = 2
MIN_EVIDENCE_CHARS = 8         # 근거 인용의 최소 길이(공백·구두점 뺀 글자 수)
MAX_RETRIES = 5                # 속도 제한·일시 오류 재시도 횟수
MAX_COURSE_RETRIES = 2         # JSON 오류·번호 누락 시 과목 단위 재시도 횟수

FEWSHOT = """[예시 1] 과목 글에 "3주차: 외부환경 분석(PEST, 5 Forces)"가 있고 후보가 "외부환경 분석하기"인 경우
{"idx": 1, "score": 3, "evidence": "3주차: 외부환경 분석(PEST, 5 Forces)"}
[예시 2] 과목 글에 "문화자원 데이터 관리와 활용을 위한 기본 원리"가 있고 후보가 "문화재 유지관리 계획하기"인 경우(단어 '문화'만 겹침)
{"idx": 2, "score": 0, "evidence": ""}
[예시 3] 과목 개요에 "사례로 법적 책임도 간단히 소개한다"가 있고 후보가 "계약 법규 검토하기"인 경우
{"idx": 3, "score": 1, "evidence": "사례로 법적 책임도 간단히 소개한다"}"""

SYSTEM_PROMPT = f"""너는 대학 과목 계획서와 NCS 능력단위 요소가 얼마나 맞는지 판정하는 심사자다.
사용자가 과목 글과 번호가 붙은 후보 요소 목록을 주면, 모든 후보 번호마다 점수와 근거를 답한다.

점수 기준:
0 = 관련 없음
1 = 주제만 스치듯 언급
2 = 수업에서 해당 내용을 실제로 다룸
3 = 핵심 내용으로 깊게 다룸(주차별 주제나 목표에 직접 나옴)

규칙:
- 과목 글에 없는 내용은 추측하지 마라.
- 단어만 겹치고 의미가 다르면 0점이다(예: 문화재 vs 데이터 관리).
- evidence는 과목 글에서 글자 그대로 복사한 문장 하나(또는 주제 하나)여야 한다. 후보 요소의 글을 인용하면 안 된다.
- 인용할 문장이 없으면 0점이고 evidence는 빈 문자열이다.
- 모든 후보 번호를 빠짐없이 한 번씩 답한다.

{FEWSHOT}"""

RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "judgements", "strict": True,
        "schema": {
            "type": "object", "additionalProperties": False, "required": ["results"],
            "properties": {"results": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["idx", "score", "evidence"],
                "properties": {"idx": {"type": "integer"}, "score": {"type": "integer"}, "evidence": {"type": "string"}},
            }}},
        },
    },
}

CACHE_FIELDS = ["course_code", "element_key", "model", "prompt_version", "status",
                "score", "raw_score", "evidence", "evidence_ok", "best_sim"]
EDGE_SCHEMA = dict(
    key=["course_code", "element_key"],
    fields=["course_code", "element_key", "unit_code", "score", "evidence", "best_sim",
            "hit_weeks", "judge_model", "prompt_version"],
    lists=["hit_weeks"],
)


def paths(test):
    """--test 여부에 따라 입력·캐시·출력 파일 경로를 정한다."""
    sfx = "_test" if test else ""
    work = GRAPH_DIR / "work"
    return (work / f"candidates{sfx}.jsonl", work / f"judge_cache{sfx}.jsonl",
            EDGES_DIR / f"course_element{sfx}.jsonl")


def norm_text(s):
    """공백·줄바꿈·구두점을 모두 없애 근거 대조용 문자열로 만든다."""
    return re.sub(r"[\W_]+", "", s or "")


def course_prompt_text(c):
    """과목명·개요·목표·주차별 주제 전체를 프롬프트에 넣을 글로 만든다(근거 검사에도 같은 글을 씀)."""
    lines = [f"과목명: {c['name']}", f"개요: {c['overview']}", f"목표: {c['goal']}", "주차별 주제:"]
    lines += [f"{i}주차: {t}" for i, t in enumerate(c["weekly_topics"], 1) if (t or "").strip()]
    return "\n".join(lines)


def candidate_text(idx, unit_name, e):
    """후보 요소 하나를 번호와 함께 능력단위 > 요소명, 수행준거·지식·기술 원문으로 펼친다."""
    out = [f"[{idx}] {unit_name} > {e['name']}"]
    for label, key in (("수행준거", "performance_criteria"), ("지식", "knowledge"), ("기술", "skills")):
        if e[key]:
            out.append(f"  {label}: " + " / ".join(e[key]))
    return "\n".join(out)


def build_user_prompt(course_text, items, units, elements):
    """과목 글과 번호 붙은 후보 목록으로 사용자 메시지를 만든다."""
    cands = "\n".join(candidate_text(i, units[r["unit_code"]], elements[r["element_key"]])
                      for i, r in enumerate(items, 1))
    return f"=== 과목 글 ===\n{course_text}\n\n=== 후보 요소 {len(items)}개 ===\n{cands}"


def evidence_ok(evidence, course_norm):
    """근거가 충분히 길고 과목 글에 실제로 들어 있는지 정규화 후 부분 문자열로 확인한다."""
    ev = norm_text(evidence)
    return len(ev) >= MIN_EVIDENCE_CHARS and ev in course_norm


def load_cache(path):
    """캐시 파일에서 현재 모델·프롬프트 버전으로 판단 끝난 (과목, 요소) 기록을 읽는다(나중 줄이 우선)."""
    done = {}
    if path.exists():
        for r in read_jsonl(path):
            if (r["model"] == JUDGE_MODEL and r["prompt_version"] == PROMPT_VERSION
                    and r["status"] == "judged" and r["element_key"]):
                done[(r["course_code"], r["element_key"])] = r
    return done


def append_cache(path, rows):
    """판단 기록을 캐시 파일 끝에 바로 이어 쓴다."""
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps({k: r[k] for k in CACHE_FIELDS}, ensure_ascii=False) + "\n")


def cache_row(course, element_key, status, **kw):
    """캐시 한 줄을 같은 속성 구성으로 만든다."""
    row = {"course_code": course, "element_key": element_key, "model": JUDGE_MODEL,
           "prompt_version": PROMPT_VERSION, "status": status, "score": None, "raw_score": None,
           "evidence": "", "evidence_ok": None, "best_sim": None}
    row.update(kw)
    return row


def call_llm(client, user_prompt, n_items, errs, usage):
    """LLM을 한 번 호출하고(일시 오류는 대기 후 재시도) 번호·점수 검증을 통과한 결과를 번호순 dict로 돌려준다."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            res = client.chat.completions.create(
                model=JUDGE_MODEL, temperature=TEMPERATURE, response_format=RESPONSE_FORMAT,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}])
            break
        except errs["retry"] as e:
            if attempt == MAX_RETRIES:
                raise
            wait = min(60, 2 ** (attempt + 1))
            print(f"  일시 오류({type(e).__name__}), {wait}초 후 재시도 {attempt + 1}/{MAX_RETRIES}", flush=True)
            time.sleep(wait)
    if res.usage:
        usage["in"] += res.usage.prompt_tokens
        usage["out"] += res.usage.completion_tokens
    results = json.loads(res.choices[0].message.content)["results"]
    by_idx = {int(r["idx"]): r for r in results}
    if len(results) != n_items or set(by_idx) != set(range(1, n_items + 1)):
        raise ValueError("후보 번호 누락/중복")
    if any(r["score"] not in (0, 1, 2, 3) for r in results):
        raise ValueError("점수 범위 오류")
    return by_idx


def judge_course(client, errs, usage, course_text, items, units, elements):
    """과목 하나의 후보들을 한 번에 판단하고 JSON·번호 오류면 과목 단위로 다시 시도한다(끝내 실패하면 None)."""
    prompt = build_user_prompt(course_text, items, units, elements)
    for attempt in range(MAX_COURSE_RETRIES + 1):
        try:
            return call_llm(client, prompt, len(items), errs, usage)
        except (ValueError, KeyError, TypeError) as e:   # JSON 파싱 오류도 ValueError의 하위
            print(f"  응답 형식 오류({e}), 과목 재시도 {attempt + 1}/{MAX_COURSE_RETRIES}", flush=True)
    return None


def estimate_tokens(text):
    """입력 토큰 수를 tiktoken으로, 없으면 글자 수로 대략 센다."""
    try:
        import tiktoken
        return len(tiktoken.get_encoding("o200k_base").encode(text, disallowed_special=()))
    except Exception:
        return len(text)


def require_judge_model():
    """JUDGE_MODEL이 비어 있으면 .env에 적으라고 안내하고 종료한다."""
    if not JUDGE_MODEL:
        print("JUDGE_MODEL이 없습니다. backend/.env(또는 루트 .env)에 JUDGE_MODEL=모델이름 한 줄을 넣어 주세요.")
        sys.exit(1)


def main():
    """후보를 과목별로 LLM 판단해 캐시에 쌓고 score≥2·근거 확인된 쌍을 course_element 엣지로 저장한다."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="시험 과목(candidates_test.jsonl)만 처리")
    ap.add_argument("--dry-run", action="store_true", help="호출 없이 호출 수와 입력 토큰 대략치만 출력")
    args = ap.parse_args()
    require_judge_model()
    cand_path, cache_path, out_path = paths(args.test)

    courses = {c["course_code"]: c for c in read_jsonl(NODES_DIR / "course.jsonl")}
    units = {u["unit_code"]: u["name"] for u in read_jsonl(NODES_DIR / "unit.jsonl")}
    elements = {e["element_key"]: e for e in read_jsonl(NODES_DIR / "element.jsonl")}
    by_course = defaultdict(list)
    for r in read_jsonl(cand_path):
        by_course[r["course_code"]].append(r)
    cache = load_cache(cache_path)

    plan, no_link, n_low = [], [], 0
    for code, rows in sorted(by_course.items()):
        rows.sort(key=lambda r: r["rank"])
        if rows[0]["best_sim"] < MIN_SIM:
            no_link.append(code)
            continue
        keep = [r for r in rows if r["best_sim"] >= MIN_SIM]
        n_low += len(rows) - len(keep)
        pending = [r for r in keep if (code, r["element_key"]) not in cache]
        if pending:
            plan.append((code, pending))
    n_cands = sum(len(p) for _, p in plan)
    print(f"모델 {JUDGE_MODEL}, 프롬프트 {PROMPT_VERSION}: 호출 예정 과목 {len(plan)}개, 후보 {n_cands}개 "
          f"(하한선 미만 제외 {n_low}개, 과목째 건너뜀 {len(no_link)}개)")

    if args.dry_run:
        tok = sum(estimate_tokens(SYSTEM_PROMPT + build_user_prompt(course_prompt_text(courses[c]), p, units, elements))
                  for c, p in plan)
        print(f"[dry-run] 호출 {len(plan)}번, 입력 토큰 대략 {tok:,}, 출력 토큰 대략 {n_cands * 60:,} (실제 호출 안 함)")
        return

    usage, failed = {"in": 0, "out": 0}, []
    if plan:
        key = load_api_key()
        if not key:
            print("OPENAI_API_KEY가 없습니다. 환경변수로 설정하거나 backend/.env(또는 루트 .env)에 "
                  "OPENAI_API_KEY=... 한 줄을 넣어 주세요.")
            sys.exit(1)
        import openai
        client = openai.OpenAI(api_key=key)
        errs = {"retry": tuple(getattr(openai, n) for n in
                               ("RateLimitError", "APIConnectionError", "APITimeoutError", "InternalServerError")
                               if hasattr(openai, n))}
        fatal = tuple(getattr(openai, n) for n in ("AuthenticationError", "PermissionDeniedError") if hasattr(openai, n))
        for n, (code, pending) in enumerate(plan, 1):
            course_text = course_prompt_text(courses[code])
            course_norm = norm_text(course_text)
            try:
                answers = judge_course(client, errs, usage, course_text, pending, units, elements)
            except fatal as e:
                print(f"인증/권한 오류로 중단합니다: {type(e).__name__}")
                sys.exit(1)
            except Exception as e:   # BadRequest 등 이 과목만 실패
                print(f"  {code} 실패: {type(e).__name__}", flush=True)
                answers = None
            if answers is None:
                failed.append(code)
                append_cache(cache_path, [cache_row(code, None, "failed")])
                continue
            rows = []
            for i, r in enumerate(pending, 1):
                a = answers[i]
                raw = int(a["score"])
                ok = True if raw == 0 else evidence_ok(a["evidence"], course_norm)
                row = cache_row(code, r["element_key"], "judged", score=raw if ok else 0, raw_score=raw,
                                evidence=a["evidence"], evidence_ok=ok, best_sim=r["best_sim"])
                rows.append(row)
                cache[(code, r["element_key"])] = row
            append_cache(cache_path, rows)
            print(f"진행 과목 {n}/{len(plan)} ({code}, 후보 {len(pending)}개)", flush=True)
    append_cache(cache_path, [cache_row(c, None, "no_ncs_link") for c in no_link])

    edges, dist, bad_ev = [], Counter(), 0
    for code, rows in by_course.items():
        for r in rows:
            j = cache.get((code, r["element_key"]))
            if not j:
                continue
            dist[j["score"]] += 1
            bad_ev += j["evidence_ok"] is False
            if j["score"] >= MIN_SCORE_FOR_EDGE and j["evidence_ok"]:
                edges.append({
                    "course_code": code, "element_key": r["element_key"], "unit_code": r["unit_code"],
                    "score": j["score"], "evidence": j["evidence"], "best_sim": r["best_sim"],
                    "hit_weeks": sorted({h["week"] for h in r["hits"] if h["week"] is not None}),
                    "judge_model": JUDGE_MODEL, "prompt_version": PROMPT_VERSION,
                })
    write_jsonl(out_path, check_rows(edges, EDGE_SCHEMA, "course_element"))
    print("점수 분포:", {s: dist.get(s, 0) for s in (0, 1, 2, 3)}, "| 근거 불일치(evidence_ok=false):", bad_ev)
    print(f"건너뛴 과목(no_ncs_link) {len(no_link)}개, 실패한 과목 {len(failed)}개 {failed}")
    print(f"사용 토큰: 입력 {usage['in']:,} + 출력 {usage['out']:,} = {usage['in'] + usage['out']:,}")
    print(f"엣지 {len(edges)}개 → {out_path}")


if __name__ == "__main__":
    main()
