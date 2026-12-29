import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict

from app.helpers.config import COURSE_ELEMENT_TYPES, NODES_DIR, candidates_path, course_element_path, course_element_stage1_path, judge_cache_path
from app.helpers.env import get_api_key, llm_params, require_judge_model
from .io_utils import check_rows, read_jsonl, read_rows, write_rows

# 판단 모델 이름은 main()에서 .env(또는 환경변수)의 JUDGE_MODEL을 읽어 정함(바꾸면 캐시 키가 달라져 새로 판단함)
PROMPT_VERSION = "v6"          # 프롬프트나 FEWSHOT을 고치면 올려서 다시 판단하게 함
TEMPERATURE = 0
MIN_SIM = 0.50                # 이보다 낮은 후보는 LLM에 보내지 않고, 과목 1위가 이보다 낮으면 과목째 건너뜀
MIN_SCORE_FOR_EDGE = 2
MIN_EVIDENCE_CHARS = 4         # 근거 인용의 최소 길이(앞쪽 라벨을 떼고 공백·구두점 뺀 글자 수)
LABEL_RE = re.compile(r"^\s*(?:\d+\s*주차|개요|목표|과목명)\s*:?\s*")   # 근거 앞에 붙은 라벨
MAX_RETRIES = 5                # 속도 제한·일시 오류 재시도 횟수
MAX_COURSE_RETRIES = 2         # JSON 오류·번호 누락·후보 이름 불일치 시 배치 단위 재시도 횟수
BATCH_SIZE = 8                 # 한 번의 호출에 보내는 후보 수(후보가 많으면 번호가 밀려서 나눠 보냄)

FEWSHOT = """[예시 1] 과목 글에 "3주차: 외부환경 분석(PEST, 5 Forces)"가 있고 후보가 "외부환경 분석하기"인 경우(주차 주제에 직접 나옴)
{"idx": 1, "name": "외부환경 분석하기", "match": "'외부환경 분석(PEST, 5 Forces)' ↔ 수행준거 '외부환경 요인을 분석할 수 있다'", "score": 3, "evidence": "외부환경 분석(PEST, 5 Forces)"}
[예시 2] 과목 글에 "문화자원 데이터 관리와 활용을 위한 기본 원리"가 있고 후보가 "문화재 유지관리 계획하기"인 경우(단어 '문화'만 겹침)
{"idx": 2, "name": "문화재 유지관리 계획하기", "match": "", "score": 0, "evidence": ""}
[예시 3] 과목 개요에 "사례로 법적 책임도 간단히 소개한다"가 있고 후보가 "계약 법규 검토하기"인 경우(분야만 스침)
{"idx": 3, "name": "계약 법규 검토하기", "match": "", "score": 1, "evidence": "사례로 법적 책임도 간단히 소개한다"}
[예시 4] 과목 글에 "7주차: 재무제표 작성과 손익 분석"이 있고 후보가 "손익계산서 작성하기"(지식: 손익계산서 구성 항목)인 경우(후보의 지식 항목이 수업 주제에 명시됨, 핵심 주제는 아님)
{"idx": 4, "name": "손익계산서 작성하기", "match": "'재무제표 작성과 손익 분석' ↔ 지식 '손익계산서 구성 항목'", "score": 2, "evidence": "재무제표 작성과 손익 분석"}
[예시 5] 분야만 같은 경우: 과목 글에 "음성 인식 모델의 마이크 입력과 잡음 제거"가 있고 후보가 "방송 음향장비 운용하기"(수행준거: 방송 제작 목적에 맞게 믹서·마이크 등 음향장비를 운용할 수 있다)인 경우(둘 다 '소리'를 다루지만 과목은 모델 입력 전처리이고 후보는 방송 장비 운용이라 구체 항목이 대응하지 않음)
{"idx": 5, "name": "방송 음향장비 운용하기", "match": "", "score": 1, "evidence": "음성 인식 모델의 마이크 입력과 잡음 제거"}
[예시 6] 같은 과목 글 "8주차: 관계형 데이터베이스 설계와 정규화" 하나에 후보 둘이 있는 경우
후보 6 "논리 데이터 모델 설계하기"(수행준거: 정규화를 적용해 논리 스키마를 설계할 수 있다) → 구체 항목(정규화, 스키마 설계)이 주제에 직접 대응하므로 2점
{"idx": 6, "name": "논리 데이터 모델 설계하기", "match": "'관계형 데이터베이스 설계와 정규화' ↔ 수행준거 '정규화를 적용해 논리 스키마를 설계'", "score": 2, "evidence": "관계형 데이터베이스 설계와 정규화"}
후보 7 "데이터베이스 서버 보안 설정하기"(수행준거: 접근 권한과 암호화 정책을 설정할 수 있다) → 같은 데이터베이스 분야지만 대응하는 항목이 없으므로 1점
{"idx": 7, "name": "데이터베이스 서버 보안 설정하기", "match": "", "score": 1, "evidence": "관계형 데이터베이스 설계와 정규화"}
[예시 8] 포괄적인 개요 문장 하나로 여러 후보에 2점을 주지 않는 경우: 과목 개요에 "본 교과목은 IoT 시스템의 구조와 설계 방법을 학습한다."만 있고 후보가 "IoT 시스템 연동 분석하기", "IoT 서비스 배포하기" 둘인 경우(개요는 어느 후보의 구체 항목도 가리키지 않음)
{"idx": 8, "name": "IoT 시스템 연동 분석하기", "match": "", "score": 1, "evidence": "IoT 시스템의 구조와 설계 방법을 학습한다"}
{"idx": 9, "name": "IoT 서비스 배포하기", "match": "", "score": 1, "evidence": "IoT 시스템의 구조와 설계 방법을 학습한다"}
[인용 형식 예시] 과목 글에 "5주차: 관계형 데이터베이스 설계와 정규화"가 있을 때
올바른 evidence: "관계형 데이터베이스 설계와 정규화"  (라벨 없이 원문 그대로)
잘못된 evidence: "데이터베이스 설계 및 정규화를 다룸"  (요약·말 바꿈), "관계형 데이터베이스 설계…"  (말줄임), "5주차: (실습) 정규화"  (줄을 건너뛰어 이어 붙임)"""

SYSTEM_PROMPT = f"""너는 대학 과목 계획서와 NCS 능력단위 요소가 얼마나 맞는지 판정하는 심사자다.
사용자가 과목 글과 번호가 붙은 후보 요소 목록을 주면, 모든 후보 번호마다 name, match, 점수, 근거를 이 순서로 답한다.

name: 그 번호 후보의 `[번호] 능력단위 > 요소명`에서 요소명(> 뒤)을 한 글자도 바꾸지 않고 그대로 적는다. 번호와 후보가 맞는지 확인하는 용도다. 항상 name을 먼저 적고, 그 후보의 글만 보고 이어서 match와 점수를 정한다.

match: '과목 글 구절' ↔ 수행준거|지식|기술 '후보 글 항목' 형식으로 한 줄에 적는다. 앞 따옴표 안은 과목 글에서, 뒤 따옴표 안은 그 번호 후보의 수행준거·지식·기술 항목에서 한 글자도 바꾸지 않고 복사한다. 후보 글에서 그대로 복사할 수 없거나 대응하는 구절이 없으면 빈 문자열이다. match를 적은 뒤에 점수를 정한다.

점수 기준(과목 글에 적힌 내용만 보고 판단한다):
0 = 관련 없음. 후보의 수행준거·지식·기술에 해당하는 내용이 과목 글에 없다(단어만 겹쳐도 0).
1 = 같은 분야의 용어나 주제만 스치듯 나오고, 후보의 수행준거·지식·기술 중 구체적인 내용은 나오지 않는다.
2 = 과목 글의 주차 주제·개요·목표에 후보의 수행준거·지식·기술 중 하나 이상이 명시적으로 나온다. 후보의 구체적인 행동·지식 항목이 과목 글의 구절과 직접 대응할 때만 2점이다. 개요·목표의 포괄적인 한 문장으로 여러 후보에 2점을 주지 말고, 분야만 같으면 1점이다.
3 = 후보의 내용이 주차 주제나 목표의 중심 내용이다(주차 주제나 목표에 직접, 핵심으로 나온다).
점수가 둘 사이에서 애매하면 더 낮은 점수를 준다. match가 빈 문자열이면 점수는 0 또는 1이다.

규칙:
- 과목 글에 없는 내용은 추측하지 마라.
- 단어만 겹치고 의미가 다르면 0점이다(예: 문화재 vs 데이터 관리).
- evidence는 `=== 과목 글 ===`에서 한 글자도 바꾸지 말고 이어진 구간 그대로 복사한 문장 하나(또는 주제 하나)여야 한다. 요약, 말 바꿈, 번역, 말줄임(…), 조사 변경을 하지 않는다. '3주차:', '개요:', '목표:' 같은 라벨은 붙이지 말고, 줄바꿈이 없는 한 줄 안에서만 복사한다(여러 줄을 건너뛰어 이어 붙이지 않는다). 복사한 구간은 4글자 이상이어야 한다.
- evidence에는 후보 요소의 글을 인용하면 안 된다(후보 글 인용은 match의 뒤 따옴표에만 쓴다).
- match의 후보 쪽 문구는 그 번호 후보 글에 적힌 항목을 그대로 인용한다. 요약하거나 새로 만들지 않는다.
- 과목 글에서 그대로 옮길 수 없는 근거는 근거가 아니다. 이 경우와 인용할 문장이 없는 경우에는 점수를 0으로 하고 evidence는 빈 문자열로 한다.
- 후보 번호는 이번 목록의 [번호]이고, match의 후보 쪽 문구는 반드시 그 번호 항목에서 복사한다. 다른 번호 항목의 글을 쓰지 않는다.
- 모든 후보 번호를 빠짐없이 한 번씩 답한다.

{FEWSHOT}"""

RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "judgements", "strict": True,
        "schema": {
            "type": "object", "additionalProperties": False, "required": ["results"],
            "properties": {"results": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["idx", "name", "match", "score", "evidence"],
                "properties": {"idx": {"type": "integer"}, "name": {"type": "string"}, "match": {"type": "string"},
                               "score": {"type": "integer"}, "evidence": {"type": "string"}},
            }}},
        },
    },
}

CACHE_FIELDS = ["course_code", "element_key", "model", "prompt_version", "status",
                "score", "raw_score", "evidence", "evidence_ok", "best_sim", "match", "match_ok"]
EDGE_SCHEMA = dict(
    key=["course_code", "element_key"],
    fields=["course_code", "element_key", "unit_code", "score", "evidence", "best_sim",
            "hit_weeks", "judge_model", "prompt_version", "score1", "verify_version"],
    lists=["hit_weeks"],
    types=COURSE_ELEMENT_TYPES,
)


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


def strip_labels(evidence):
    """근거 앞에 붙은 '3주차:', '개요:', '목표:' 같은 라벨을 모두 뗀다."""
    prev = None
    while prev != evidence:
        prev, evidence = evidence, LABEL_RE.sub("", evidence, count=1)
    return evidence


def line_norms(course_text):
    """과목 글을 줄 단위로 정규화한 집합(짧은 근거가 원문 한 줄 전체와 같은지 볼 때 씀)."""
    return {norm_text(l) for l in re.split(r"[\r\n]+", course_text) if norm_text(l)}


def evidence_ok(evidence, course_norm, lines=()):
    """라벨을 뗀 근거가 충분히 길고 과목 글에 실제로 들어 있는지 정규화 후 부분 문자열로 확인한다.
    너무 짧아도 원문의 한 줄 전체와 같으면(라벨 포함 비교) 통과시킨다."""
    ev = norm_text(strip_labels(evidence))
    if ev and ev in course_norm and len(ev) >= MIN_EVIDENCE_CHARS:
        return True
    return bool(ev) and ev in course_norm and norm_text(evidence) in lines


MATCH_RE = re.compile(r"↔\s*(?:수행준거|지식|기술)\s*['\"‘“](.+?)['\"’”]\s*$")


def match_ok(match, cand_text):
    """match의 후보 쪽 인용 문구가 후보 글(능력단위명·요소명·수행준거·지식·기술)에 실제로 있는지 확인한다."""
    m = MATCH_RE.search((match or "").strip())
    if not m:
        return False
    q = norm_text(m.group(1))
    return len(q) >= MIN_EVIDENCE_CHARS and q in norm_text(cand_text)


def load_cache(path, model):
    """캐시 파일에서 현재 모델·프롬프트 버전으로 판단 끝난 (과목, 요소) 기록을 읽는다(나중 줄이 우선)."""
    done = {}
    if path.exists():
        for r in read_jsonl(path):
            if (r["model"] == model and r["prompt_version"] == PROMPT_VERSION
                    and r["status"] == "judged" and r["element_key"]):
                done[(r["course_code"], r["element_key"])] = r
    return done


def append_cache(path, rows):
    """판단 기록을 캐시 파일 끝에 바로 이어 쓴다."""
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps({k: r[k] for k in CACHE_FIELDS}, ensure_ascii=False) + "\n")


def cache_row(model, course, element_key, status, **kw):
    """캐시 한 줄을 같은 속성 구성으로 만든다."""
    row = {"course_code": course, "element_key": element_key, "model": model,
           "prompt_version": PROMPT_VERSION, "status": status, "score": None, "raw_score": None,
           "evidence": "", "evidence_ok": None, "best_sim": None, "match": "", "match_ok": None}
    row.update(kw)
    return row


def call_llm(client, model, user_prompt, n_items, errs, usage, names):
    """LLM을 한 번 호출하고(일시 오류는 대기 후 재시도) 번호·점수 검증을 통과한 결과를 번호순 dict로 돌려준다."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            res = client.chat.completions.create(
                model=model, **llm_params(model, TEMPERATURE), response_format=RESPONSE_FORMAT,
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
    for i, expected in enumerate(names, 1):   # 번호가 밀렸는지 요소명으로 확인
        got, exp = norm_text(by_idx[i].get("name")), norm_text(expected)
        if not got or (got != exp and got not in exp and exp not in got):
            raise ValueError(f"후보 이름 불일치(번호 {i})")
    return by_idx


def make_batches(items, size=BATCH_SIZE):
    """후보를 순서대로 size개씩 자른다(배치 안에서는 번호를 1부터 다시 매김)."""
    return [items[i:i + size] for i in range(0, len(items), size)]


def judge_course(client, model, errs, usage, course_text, items, units, elements):
    """과목 하나의 후보들을 배치로 나눠 판단하고 전체 번호(1부터) -> 답 dict를 돌려준다.
    JSON·번호·후보 이름 오류면 그 배치만 다시 시도하고, 끝내 실패한 배치의 후보는 dict에서 빠진다."""
    answers = {}
    for start in range(0, len(items), BATCH_SIZE):
        batch = items[start:start + BATCH_SIZE]
        prompt = build_user_prompt(course_text, batch, units, elements)
        names = [elements[r["element_key"]]["name"] for r in batch]
        for attempt in range(MAX_COURSE_RETRIES + 1):
            try:
                got = call_llm(client, model, prompt, len(batch), errs, usage, names)
            except (ValueError, KeyError, TypeError) as e:   # JSON 파싱 오류도 ValueError의 하위
                print(f"  응답 형식 오류({e}), 배치 재시도 {attempt + 1}/{MAX_COURSE_RETRIES}", flush=True)
                continue
            for k, a in got.items():
                answers[start + k] = a
            break
    return answers


def estimate_tokens(text):
    """입력 토큰 수를 tiktoken으로, 없으면 글자 수로 대략 센다."""
    try:
        import tiktoken
        return len(tiktoken.get_encoding("o200k_base").encode(text, disallowed_special=()))
    except Exception:
        return len(text)


def main():
    """후보를 과목별로 LLM 판단해 캐시에 쌓고 score≥2·근거 확인된 쌍을 course_element 엣지로 저장한다."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="시험 과목(candidates_test.parquet)만 처리")
    ap.add_argument("--dry-run", action="store_true", help="호출 없이 호출 수와 입력 토큰 대략치만 출력")
    args = ap.parse_args()
    model = require_judge_model()
    cand_path, cache_path, out_path = candidates_path(args.test), judge_cache_path(args.test), course_element_path(args.test)

    courses = {c["course_code"]: c for c in read_rows(NODES_DIR / "course.parquet")}
    units = {u["unit_code"]: u["name"] for u in read_rows(NODES_DIR / "unit.parquet")}
    elements = {e["element_key"]: e for e in read_rows(NODES_DIR / "element.parquet")}
    by_course = defaultdict(list)
    for r in read_rows(cand_path):
        by_course[r["course_code"]].append(r)
    cache = load_cache(cache_path, model)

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
    print(f"모델 {model}, 프롬프트 {PROMPT_VERSION}: 호출 예정 과목 {len(plan)}개, 후보 {n_cands}개 "
          f"(하한선 미만 제외 {n_low}개, 과목째 건너뜀 {len(no_link)}개)")

    if args.dry_run:
        batches = [(c, b) for c, p in plan for b in make_batches(p)]
        tok = sum(estimate_tokens(SYSTEM_PROMPT + build_user_prompt(course_prompt_text(courses[c]), b, units, elements))
                  for c, b in batches)
        print(f"[dry-run] 호출 {len(batches)}번(배치 {BATCH_SIZE}개씩), 입력 토큰 대략 {tok:,}, 출력 토큰 대략 {n_cands * 70:,} (실제 호출 안 함)")
        return

    usage, failed = {"in": 0, "out": 0}, []
    if plan:
        key = get_api_key()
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
            course_lines = line_norms(course_text)
            try:
                answers = judge_course(client, model, errs, usage, course_text, pending, units, elements)
            except fatal as e:
                print(f"인증/권한 오류로 중단합니다: {type(e).__name__}")
                sys.exit(1)
            except Exception as e:   # BadRequest 등 이 과목만 실패
                print(f"  {code} 실패: {type(e).__name__}", flush=True)
                answers = None
            answers = answers or {}
            rows = []
            for i, r in enumerate(pending, 1):
                if i not in answers:   # 끝내 실패한 배치의 후보는 캐시에 남기지 않아 다음 실행에서 다시 판단함
                    continue
                a = answers[i]
                raw = int(a["score"])
                ok = True if raw == 0 else evidence_ok(a["evidence"], course_norm, course_lines)
                score = raw if ok else 0
                m_ok = match_ok(a.get("match"), candidate_text(i, units[r["unit_code"]], elements[r["element_key"]]))
                if score >= 2 and not m_ok:   # match의 후보 쪽 인용이 후보 글에 없으면 1점으로 낮춤
                    score = 1
                row = cache_row(model, code, r["element_key"], "judged", score=score, raw_score=raw,
                                evidence=a["evidence"], evidence_ok=ok, best_sim=r["best_sim"],
                                match=a.get("match") or "", match_ok=m_ok)
                rows.append(row)
                cache[(code, r["element_key"])] = row
            append_cache(cache_path, rows)
            if len(answers) < len(pending):
                failed.append(code)
                append_cache(cache_path, [cache_row(model, code, None, "failed")])
                print(f"  {code}: 후보 {len(pending) - len(answers)}개 판단 실패(다음 실행에서 다시 판단)", flush=True)
            print(f"진행 과목 {n}/{len(plan)} ({code}, 후보 {len(pending)}개)", flush=True)
    append_cache(cache_path, [cache_row(model, c, None, "no_ncs_link") for c in no_link])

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
                    "judge_model": model, "prompt_version": PROMPT_VERSION,
                    "score1": j["score"], "verify_version": "",   # verify(2단계)를 거치면 이 열이 채워짐
                })
    edges = check_rows(edges, EDGE_SCHEMA, "course_element")
    write_rows(out_path, edges, EDGE_SCHEMA["types"])
    write_rows(course_element_stage1_path(args.test), edges, EDGE_SCHEMA["types"])   # 1단계 결과 보존본(verify가 읽음)
    print("점수 분포:", {s: dist.get(s, 0) for s in (0, 1, 2, 3)}, "| 근거 불일치(evidence_ok=false):", bad_ev)
    print(f"건너뛴 과목(no_ncs_link) {len(no_link)}개, 실패한 과목 {len(failed)}개 {failed}")
    print(f"사용 토큰: 입력 {usage['in']:,} + 출력 {usage['out']:,} = {usage['in'] + usage['out']:,}")
    print(f"엣지 {len(edges)}개 → {out_path}")


if __name__ == "__main__":
    main()
