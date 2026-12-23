"""2단계 점검: judge(1단계)가 2점 이상으로 판정한 과목-요소 엣지를 근거 구절과 후보만 보여 주고 다시 점검한다.

1단계 결과(course_element_stage1*.parquet)는 그대로 두고, 점검을 거친 최종 점수로 course_element*.parquet을 다시 쓴다.
2단계는 점수를 올리지 않는다: 2점은 keep이면 2, demote이면 1 / 3점은 demote이면 1, keep+central이면 3, keep이고 central이 아니면 2.
같은 문장을 근거로 2점 이상을 받은 후보가 과목마다 상한(개요·목표 줄 3개, 주차 줄 4개)을 넘으면 점수가 높은 순으로 남기고
나머지는 점검 호출 없이 1점으로 낮춘다.

실행(backend/ 에서):
  python -m app.graph.verify --test --dry-run   # 호출 수·토큰 대략치만 출력
  python -m app.graph.verify --test             # 시험 과목 점검(애매하면 keep)
  python -m app.graph.verify --test --strict    # 변형: 애매하면 demote(캐시는 따로 쌓임)
  python -m app.graph.verify --test --no-cap    # 같은 문장 반복 상한 검사를 끔
  python -m app.graph.verify --test --relax-a   # 변형 s2v2: 기준 A 완화(기본은 s2v1)
"""
import argparse
import json
import re
import shutil
import sys
import time
from collections import Counter, defaultdict

from app.helpers.config import NODES_DIR, course_element_path, course_element_stage1_path, verify_cache_path
from app.helpers.env import get_api_key, llm_params, require_judge_model
from .io_utils import check_rows, read_jsonl, read_rows, write_rows
from .judge import (EDGE_SCHEMA, MAX_RETRIES, TEMPERATURE, candidate_text, course_prompt_text,
                    estimate_tokens, norm_text, strip_labels)

VERIFY_BASE = "s2v1"           # 기본 프롬프트의 점검 버전. 프롬프트나 예시를 고치면 올려서 다시 점검하게 함
VERIFY_RELAXED = "s2v2"        # --relax-a: 기준 A 완화판(개요·목표 문장이어도 후보 핵심 용어가 있으면 keep)
BATCH_SIZE = 8                 # 한 번의 호출에 보내는 쌍 수
MAX_BATCH_RETRIES = 2          # JSON 오류·번호 누락·후보 이름 불일치 시 배치 단위 재시도 횟수
CAP_OVERVIEW = 3               # 개요·목표 줄을 근거로 2점 이상을 받을 수 있는 후보 수 상한(과목마다)
CAP_WEEK = 4                   # 주차 줄 등 그 밖의 줄을 근거로 한 상한
LINE_MAX = 220                 # 프롬프트에 넣는 근거 줄 길이 상한(글자)

VERIFY_CACHE_FIELDS = ["course_code", "element_key", "model", "stage1_version", "verify_version", "status",
                       "score1", "final_score", "verdict", "criteria", "central", "reason"]

RULE_KEEP = "점검 기준(명확하게 해당하면 demote, 애매하면 keep):"
RULE_STRICT = "점검 기준(해당할 가능성이 있으면 demote, 애매하면 demote):"

SYSTEM_TEMPLATE = """너는 이미 2점 이상으로 판정된 (과목 근거 구절, NCS 후보 요소) 쌍을 다시 점검하는 검수자다.
사용자가 과목명과 번호가 붙은 쌍(과목 글의 근거 구절, 그 구절이 나온 줄, 후보 요소)을 주면, 모든 번호마다 name, criteria, verdict, central, reason을 이 순서로 답한다.
판단할 것은 하나다: 이 수업이 후보 요소의 수행준거·지식·기술 중 하나를 실제로 다룬다고 근거 구절만으로 읽을 수 있는가.

name: 그 번호 후보의 요소명(`[번호] 능력단위 > 요소명`의 > 뒤)을 한 글자도 바꾸지 않고 그대로 적는다. 번호와 후보가 맞는지 확인하는 용도다.

{rule}
{rule_a}
B 맥락 한정어: 후보에 대상·분야 한정어(예: 가스시설, 차량용, 블록체인, 공간정보, 항공기)가 있는데 근거 구절에 같은 대상·분야가 없고 일반 단어(안전성 평가, 테스트, 데이터 분석)만 같다.
C 수준 차이: 근거 구절은 개념 소개나 체험 실습 수준인데 후보는 현장 직무 수행(도면 검토, 시스템 운영·배포, 보고서 작성 등)이다.
D 말만 같음: 같은 단어를 쓰지만 다루는 대상이나 행동이 다르다.
해당하는 기준 문자를 criteria에 적고(해당 없으면 "none"), A~D 중 하나라도 해당하면 verdict는 demote, 아니면 keep이다.

central: verdict가 keep이고 근거 구절이 주차 주제나 목표의 중심 내용이며 후보의 핵심 행동·지식과 직접 대응하면 true, 아니면 false.
reason: 판단 이유를 한 문장(40자 안팎)으로 적는다.

규칙:
- 근거 구절에 없는 내용은 추측하지 마라.
- 후보 번호는 이번 목록의 [번호]이고, 다른 번호 항목의 글을 쓰지 않는다.
- 모든 번호를 빠짐없이 한 번씩 답한다.

[예시 1] 근거 "인공지능자율주행 기술 이해", 후보 "자율주행 모듈 데이터 분석하기"(수행준거: 제어모듈의 서비스 데이터를 분석할 수 있다)
{{"idx": 1, "name": "자율주행 모듈 데이터 분석하기", "criteria": "A", "verdict": "demote", "central": false, "reason": "개론 주제어일 뿐 데이터 분석 항목이 없음"}}
[예시 2] 근거 "12주차: AI 안전성 평가 방법론", 후보 "안전성 평가 결과 활용하기"(수행준거: 가스시설 점검 결과로 사용금지를 판단할 수 있다)
{{"idx": 2, "name": "안전성 평가 결과 활용하기", "criteria": "B", "verdict": "demote", "central": false, "reason": "가스시설 맥락이 근거에 없음"}}
[예시 3] 근거 "3D 모델링 도구(Tinkercad)를 활용한 설계 실습", 후보 "제작도면 검토하기"(수행준거: 설계도면의 BOM 리스트를 확인할 수 있다)
{{"idx": 3, "name": "제작도면 검토하기", "criteria": "C", "verdict": "demote", "central": false, "reason": "체험 실습 수준과 도면 검토 직무의 차이"}}
[예시 4] 근거 "특히, 데이터 편향 방지, 프라이버시 보호", 후보 "인공지능 데이터 정제하기"(수행준거: 오류 데이터를 분석하고 정제할 수 있다)
{{"idx": 4, "name": "인공지능 데이터 정제하기", "criteria": "D", "verdict": "demote", "central": false, "reason": "편향 방지는 오류 데이터 정제가 아님"}}
[예시 5] 근거 "14주차: 정규화", 후보 "데이터베이스 정규화하기"(수행준거: 함수 종속성을 분석해 정규화 대상을 도출할 수 있다)
{{"idx": 5, "name": "데이터베이스 정규화하기", "criteria": "none", "verdict": "keep", "central": true, "reason": "주차 주제가 후보 핵심과 직접 대응"}}
[예시 6] 근거 "5주차: 안드로이드 UI 실습", 후보 "UI 제작하기"(수행준거: GUI 가이드에 따라 UI를 제작할 수 있다)
{{"idx": 6, "name": "UI 제작하기", "criteria": "none", "verdict": "keep", "central": true, "reason": "UI 제작 실습이 직접 대응"}}
[예시 7] 근거 "9주차: 프롬프트 인젝션 공격 원리 및 유형", 후보 "생성형 AI 기반 프로덕트 보안성 점검하기"(수행준거: 보안 취약점을 분석할 수 있다)
{{"idx": 7, "name": "생성형 AI 기반 프로덕트 보안성 점검하기", "criteria": "none", "verdict": "keep", "central": false, "reason": "취약점 유형을 다루나 점검 실습은 아님"}}{extra_example}"""

# 기준 A 문장: 기본(s2v1)과 완화판(s2v2). 예시 8은 완화판에만 붙는다.
RULE_A_ORIGINAL = "A 포괄 표현: 근거가 '~의 이해', '~개론', '~기초', '~를 학습한다' 같은 포괄 표현이거나 개요·목표의 일반 문장이고, 후보의 구체 항목을 가리키지 않는다."
RULE_A_RELAXED = ("A 포괄 표현: 근거가 '~의 이해', '~개론', '~기초', '~를 학습한다' 같은 포괄 표현뿐이고, 후보의 핵심 용어(요소명의 핵심 명사구)가 근거 구절에 없다. "
                  "근거가 개요·목표 문장이어도 후보의 핵심 용어가 그 문장에 들어 있으면 A가 아니다.")
EXAMPLE_8_RELAXED = """
[예시 8] 근거 "목표: 관계형 데이터베이스의 정규화와 질의 최적화를 학습한다", 후보 "데이터베이스 정규화하기"(수행준거: 함수 종속성을 분석해 정규화 대상을 도출할 수 있다)
{{"idx": 8, "name": "데이터베이스 정규화하기", "criteria": "none", "verdict": "keep", "central": false, "reason": "목표 문장에 정규화가 직접 나옴"}}"""

RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "verifications", "strict": True,
        "schema": {
            "type": "object", "additionalProperties": False, "required": ["results"],
            "properties": {"results": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["idx", "name", "criteria", "verdict", "central", "reason"],
                "properties": {"idx": {"type": "integer"}, "name": {"type": "string"},
                               "criteria": {"type": "string", "enum": ["A", "B", "C", "D", "none"]},
                               "verdict": {"type": "string", "enum": ["keep", "demote"]},
                               "central": {"type": "boolean"}, "reason": {"type": "string"}},
            }}},
        },
    },
}


def system_prompt(strict, relax_a=False):
    """애매할 때 keep(기본)인지 demote(--strict)인지, 기준 A를 완화했는지(--relax-a)에 맞춰 바꾼 시스템 프롬프트를 돌려준다."""
    return SYSTEM_TEMPLATE.format(
        rule=RULE_STRICT if strict else RULE_KEEP,
        rule_a=RULE_A_RELAXED if relax_a else RULE_A_ORIGINAL,
        extra_example=EXAMPLE_8_RELAXED.format() if relax_a else "")


def verify_version(strict, cap, relax_a=False):
    """캐시 키에 쓰는 점검 버전(변형마다 달라서 따로 쌓임). 상한 검사는 캐시와 무관해서 버전에 넣지 않는다."""
    return (VERIFY_RELAXED if relax_a else VERIFY_BASE) + ("-strict" if strict else "-keep")


def evidence_line(course_text, evidence):
    """근거가 들어 있는 과목 글의 줄과 그 줄이 개요·목표 줄인지를 돌려준다(못 찾으면 근거만)."""
    q = norm_text(strip_labels(evidence))
    for line in re.split(r"[\r\n]+", course_text):
        if q and q in norm_text(line):
            return line.strip()[:LINE_MAX], line.startswith(("개요:", "목표:"))
    return (evidence or "")[:LINE_MAX], False


def cap_shared_evidence(edges, course_texts):
    """한 과목에서 같은 근거 문장으로 2점 이상을 받은 후보가 상한을 넘으면 점수·best_sim 높은 순으로 남기고
    나머지 (과목, 요소) 집합을 돌려준다(개요·목표 줄 근거는 CAP_OVERVIEW, 그 밖은 CAP_WEEK)."""
    groups = defaultdict(list)
    for e in edges:
        groups[(e["course_code"], norm_text(strip_labels(e["evidence"])))].append(e)
    capped = set()
    for (code, _), es in groups.items():
        _, is_ov = evidence_line(course_texts[code], es[0]["evidence"])
        cap = CAP_OVERVIEW if is_ov else CAP_WEEK
        if len(es) > cap:
            es.sort(key=lambda e: (-e["score"], -e["best_sim"], e["element_key"]))
            capped |= {(e["course_code"], e["element_key"]) for e in es[cap:]}
    return capped


def build_user_prompt(course_name, items, course_text, units, elements):
    """과목명과 번호 붙은 점검 쌍(근거 구절, 근거 줄, 후보) 목록으로 사용자 메시지를 만든다."""
    parts = []
    for i, e in enumerate(items, 1):
        line, _ = evidence_line(course_text, e["evidence"])
        cand = candidate_text(i, units[e["unit_code"]], elements[e["element_key"]]).replace("\n", "\n    ")
        parts.append(f'[{i}] 근거 구절: "{e["evidence"]}"\n    근거가 나온 줄: "{line}"\n    후보: {cand.split("] ", 1)[1]}')
    return f"=== 과목 ===\n과목명: {course_name}\n\n=== 점검할 쌍 {len(items)}개 ===\n" + "\n".join(parts)


def call_llm(client, model, system, user_prompt, names, errs, usage):
    """LLM을 한 번 호출하고(일시 오류는 대기 후 재시도) 번호·이름 검증을 통과한 결과를 번호순 dict로 돌려준다."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            res = client.chat.completions.create(
                model=model, **llm_params(model, TEMPERATURE), response_format=RESPONSE_FORMAT,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user_prompt}])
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
    if len(results) != len(names) or set(by_idx) != set(range(1, len(names) + 1)):
        raise ValueError("번호 누락/중복")
    for i, expected in enumerate(names, 1):
        got, exp = norm_text(by_idx[i].get("name")), norm_text(expected)
        if not got or (got != exp and got not in exp and exp not in got):
            raise ValueError(f"후보 이름 불일치(번호 {i})")
    return by_idx


def verify_course(client, model, errs, usage, system, course_name, course_text, items, units, elements):
    """과목 하나의 점검 대상을 배치로 나눠 호출하고 전체 번호(1부터) -> 답 dict를 돌려준다(끝내 실패한 배치는 빠짐)."""
    answers = {}
    for start in range(0, len(items), BATCH_SIZE):
        batch = items[start:start + BATCH_SIZE]
        prompt = build_user_prompt(course_name, batch, course_text, units, elements)
        names = [elements[e["element_key"]]["name"] for e in batch]
        for attempt in range(MAX_BATCH_RETRIES + 1):
            try:
                got = call_llm(client, model, system, prompt, names, errs, usage)
            except (ValueError, KeyError, TypeError) as e:
                print(f"  응답 형식 오류({e}), 배치 재시도 {attempt + 1}/{MAX_BATCH_RETRIES}", flush=True)
                continue
            for k, a in got.items():
                answers[start + k] = a
            break
    return answers


def final_score(score1, verdict, central):
    """1단계 점수와 점검 결과로 최종 점수를 정한다(점수를 올리지 않는다)."""
    if verdict == "demote":
        return 1
    if score1 >= 3:
        return 3 if central else 2
    return score1


def load_cache(path, model, stage1_version, ver):
    """캐시에서 현재 모델·1단계 버전·점검 버전으로 끝난 (과목, 요소) 기록을 읽는다(나중 줄이 우선)."""
    done = {}
    if path.exists():
        for r in read_jsonl(path):
            if (r["model"] == model and r["stage1_version"] == stage1_version
                    and r["verify_version"] == ver and r["status"] == "verified"):
                done[(r["course_code"], r["element_key"])] = r
    return done


def append_cache(path, rows):
    """점검 기록을 캐시 파일 끝에 바로 이어 쓴다."""
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps({k: r[k] for k in VERIFY_CACHE_FIELDS}, ensure_ascii=False) + "\n")


def main():
    """1단계 엣지를 읽어 상한 검사와 2단계 점검을 거친 최종 점수로 course_element 엣지를 다시 쓴다."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="시험 과목(course_element_test.parquet)만 처리")
    ap.add_argument("--dry-run", action="store_true", help="호출 없이 호출 수와 입력 토큰 대략치만 출력")
    ap.add_argument("--strict", action="store_true", help="변형: 애매하면 demote(기본은 애매하면 keep)")
    ap.add_argument("--relax-a", action="store_true", help="변형 s2v2: 개요·목표 문장이어도 후보 핵심 용어가 있으면 keep(캐시는 따로)")
    ap.add_argument("--no-cap", action="store_true", help="같은 문장 반복 상한 검사를 끔")
    args = ap.parse_args()
    model = require_judge_model()
    out_path, stage1_path, cache_path = course_element_path(args.test), course_element_stage1_path(args.test), verify_cache_path(args.test)
    ver = verify_version(args.strict, not args.no_cap, args.relax_a)

    if not stage1_path.exists():   # judge가 1단계 보존본을 못 만든 오래된 결과면 지금 엣지 파일을 1단계로 본다
        if not out_path.exists():
            sys.exit(f"입력 파일이 없습니다: {out_path} (judge를 먼저 실행하세요)")
        shutil.copyfile(out_path, stage1_path)
        print(f"1단계 보존본이 없어 {out_path.name}을 {stage1_path.name}으로 복사했습니다.")
    stage1 = [dict(r, score1=r.get("score1") or r["score"], verify_version=r.get("verify_version", ""))
              for r in read_rows(stage1_path)]
    courses = {c["course_code"]: c for c in read_rows(NODES_DIR / "course.parquet")}
    units = {u["unit_code"]: u["name"] for u in read_rows(NODES_DIR / "unit.parquet")}
    elements = {e["element_key"]: e for e in read_rows(NODES_DIR / "element.parquet")}
    course_texts = {c: course_prompt_text(courses[c]) for c in {e["course_code"] for e in stage1}}
    stage1_version = ",".join(sorted({e["prompt_version"] for e in stage1})) or "none"

    capped = set() if args.no_cap else cap_shared_evidence(stage1, course_texts)
    cache = load_cache(cache_path, model, stage1_version, ver)
    pending = defaultdict(list)
    for e in sorted(stage1, key=lambda e: (e["course_code"], -e["best_sim"], e["element_key"])):
        k = (e["course_code"], e["element_key"])
        if k not in capped and k not in cache:
            pending[e["course_code"]].append(e)
    n_pending = sum(len(v) for v in pending.values())
    n_calls = sum(-(-len(v) // BATCH_SIZE) for v in pending.values())
    print(f"모델 {model}, 점검 {ver}(1단계 {stage1_version}): 1단계 엣지 {len(stage1)}개, 상한으로 낮춤 {len(capped)}개, "
          f"캐시 {len(cache)}개, 점검할 쌍 {n_pending}개 / 과목 {len(pending)}개 / 호출 {n_calls}번")

    system = system_prompt(args.strict, args.relax_a)
    if args.dry_run:
        tok = 0
        for code, es in pending.items():
            for s in range(0, len(es), BATCH_SIZE):
                tok += estimate_tokens(system + build_user_prompt(courses[code]["name"], es[s:s + BATCH_SIZE],
                                                                  course_texts[code], units, elements))
        print(f"[dry-run] 호출 {n_calls}번, 입력 토큰 대략 {tok:,}, 출력 토큰 대략 {n_pending * 60:,} (실제 호출 안 함)")
        return

    usage, failed = {"in": 0, "out": 0}, []
    if pending:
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
        for n, (code, es) in enumerate(sorted(pending.items()), 1):
            try:
                answers = verify_course(client, model, errs, usage, system, courses[code]["name"],
                                        course_texts[code], es, units, elements)
            except fatal as ex:
                print(f"인증/권한 오류로 중단합니다: {type(ex).__name__}")
                sys.exit(1)
            except Exception as ex:   # BadRequest 등 이 과목만 실패
                print(f"  {code} 실패: {type(ex).__name__}", flush=True)
                answers = {}
            rows = []
            for i, e in enumerate(es, 1):
                if i not in answers:   # 끝내 실패한 쌍은 캐시에 남기지 않아 다음 실행에서 다시 점검함
                    continue
                a = answers[i]
                row = {"course_code": code, "element_key": e["element_key"], "model": model,
                       "stage1_version": stage1_version, "verify_version": ver, "status": "verified",
                       "score1": e["score1"], "final_score": final_score(e["score1"], a["verdict"], bool(a["central"])),
                       "verdict": a["verdict"], "criteria": a["criteria"], "central": bool(a["central"]),
                       "reason": a["reason"]}
                rows.append(row)
                cache[(code, e["element_key"])] = row
            append_cache(cache_path, rows)
            if len(answers) < len(es):
                failed.append(code)
            print(f"진행 과목 {n}/{len(pending)} ({code}, 쌍 {len(es)}개)", flush=True)

    final, dist, crit, unchecked = [], Counter(), Counter(), 0
    for e in stage1:
        k = (e["course_code"], e["element_key"])
        if k in capped:
            score = 1
            crit["cap"] += 1
        elif k in cache:
            score = cache[k]["final_score"]
            crit[cache[k]["criteria"] if cache[k]["verdict"] == "demote" else "keep"] += 1
        else:   # 점검에 실패해 결과가 없는 쌍은 1단계 점수를 그대로 둔다
            score = e["score1"]
            unchecked += 1
        dist[(e["score1"], score)] += 1
        if score >= 2:
            final.append(dict(e, score=score, verify_version=ver))
    write_rows(out_path, check_rows(final, EDGE_SCHEMA, "course_element"), EDGE_SCHEMA["types"])
    print("점수 변화(1단계→최종):", {f"{a}→{b}": n for (a, b), n in sorted(dist.items())})
    print("분류:", dict(crit), f"| 점검 못 한 쌍 {unchecked}개" + (f" | 실패 과목 {failed}" if failed else ""))
    print(f"사용 토큰: 입력 {usage['in']:,} + 출력 {usage['out']:,} = {usage['in'] + usage['out']:,}")
    print(f"엣지 {len(stage1)}개 → {len(final)}개 → {out_path}")


if __name__ == "__main__":
    main()
