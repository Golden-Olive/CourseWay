"""검색 채점 (실제 DB + 실제 LLM으로 돌림)

backend 폴더에서 실행:
    python -m tests.search_eval.run_eval                          # 전체 채점
    python -m tests.search_eval.run_eval --cat 이어묻기            # 이 이름이 들어간 분류만
    python -m tests.search_eval.run_eval --save baseline          # 결과를 results/baseline.json에 저장
    python -m tests.search_eval.run_eval --compare baseline       # 저장해 둔 결과와 비교 (고쳐서 좋아졌나/나빠졌나)
    python -m tests.search_eval.run_eval --workers 4 --show-pass  # 동시에 4개, 통과한 것도 출력

- 한 케이스(대화 한 줄기)는 순서대로, 케이스끼리는 동시에 돌림
- 질문 1개당 LLM 약 2번 → 케이스 100개면 비용은 1~2센트 정도
- 통과 기준은 cases.py 설명 참고 (질문 종류 / 나와야 할 이름 / 나오면 안 되는 이름 / 이어받는 값)
"""
import argparse
import json
import logging
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from app.search.models import SearchContext

from .cases import all_cases

RESULTS = Path(__file__).parent / "results"


def _norm(text: str) -> str:
    return "".join(str(text).split()).lower()


def _shown_text(answer) -> str:
    """답에 나온 모든 글 (카드 안의 값 + 설명 문장)"""
    cards = json.dumps([asdict(c) for c in answer.cards], ensure_ascii=False)
    return _norm(cards + answer.answer)


def check_turn(turn: dict, answer) -> list[str]:
    """실패 이유 목록 (비어 있으면 통과)"""
    fails = []
    ctx = answer.context
    if "intent" in turn and ctx.intent not in turn["intent"]:
        fails.append(f"질문 종류 {ctx.intent} (기대 {turn['intent']})")
    shown = _shown_text(answer)
    missing = [n for n in turn.get("show_all", []) if _norm(n) not in shown]
    if missing:
        fails.append(f"빠진 이름 {len(missing)}/{len(turn['show_all'])}: {missing[:3]}")
    if turn.get("show_any") and not any(_norm(n) in shown for n in turn["show_any"]):
        fails.append(f"기대한 이름이 하나도 없음 (예: {turn['show_any'][:2]})")
    leaked = [n for n in turn.get("not_show", []) if _norm(n) in shown]
    if leaked:
        fails.append(f"나오면 안 되는 이름: {leaked}")
    for k, v in turn.get("ctx", {}).items():
        got = getattr(ctx, k)
        if got != v:
            fails.append(f"이어받는 값 {k}={got} (기대 {v})")
    if turn.get("found") and answer.route.value in ("none", "llm"):              # AI 일반 지식은 학교 자료를 찾은 게 아님
        fails.append(f"못 찾음(route={answer.route.value})")
    return fails


def run_case(service, case: dict) -> dict:
    context = SearchContext()
    turns = []
    for turn in case["turns"]:
        try:
            answer = service.ask(turn["q"], context)
        except Exception as e:                                   # 서비스가 터져도 채점은 계속
            turns.append({"q": turn["q"], "fails": [f"오류: {e}"], "intent": None, "route": None, "context": {}})
            break
        fails = check_turn(turn, answer)
        turns.append({"q": turn["q"], "fails": fails, "intent": answer.context.intent, "route": answer.route.value,
                      "context": {k: v for k, v in asdict(answer.context).items() if v}, "answer": answer.answer[:120]})
        context = answer.context
    ok = len(turns) == len(case["turns"]) and all(not t["fails"] for t in turns)
    return {"id": case["id"], "cat": case["cat"], "ok": ok, "turns": turns}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cat", help="분류 이름에 이 글자가 들어간 것만")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--save", help="결과 저장 이름 (results/<이름>.json)")
    ap.add_argument("--compare", help="비교할 저장 결과 이름")
    ap.add_argument("--show-pass", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(level=logging.WARNING)
    from app.server.api.deps import _build_search_service
    service = _build_search_service()

    cases = [c for c in all_cases() if not args.cat or args.cat in c["cat"]]
    print(f"케이스 {len(cases)}개 채점 시작 (동시 {args.workers}개)")
    start = time.perf_counter()
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(lambda c: run_case(service, c), cases))
    print(f"끝 ({time.perf_counter() - start:.0f}초)\n")

    by_cat = defaultdict(lambda: [0, 0])
    for r in results:
        by_cat[r["cat"]][1] += 1
        by_cat[r["cat"]][0] += r["ok"]
    print(f"{'분류':<28}{'통과':>6}{'전체':>6}{'정답률':>8}")
    for cat, (ok, total) in sorted(by_cat.items()):
        print(f"{cat:<28}{ok:>6}{total:>6}{ok / total:>8.0%}")
    ok_all = sum(r["ok"] for r in results)
    print(f"{'합계':<28}{ok_all:>6}{len(results):>6}{ok_all / len(results):>8.0%}\n")

    for r in results:
        if r["ok"] and not args.show_pass:
            continue
        print(f"{'O' if r['ok'] else 'X'} [{r['cat']}] {r['id']}")
        for t in r["turns"]:
            print(f"    질문: {t['q']}  → {t['intent']} / {t['route']} / {t['context']}")
            for f in t["fails"]:
                print(f"      ✗ {f}")

    RESULTS.mkdir(exist_ok=True)
    if args.save:
        (RESULTS / f"{args.save}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n저장: results/{args.save}.json")
    if args.compare:
        old = {r["id"]: r["ok"] for r in json.loads((RESULTS / f"{args.compare}.json").read_text(encoding="utf-8"))}
        better = [r["id"] for r in results if r["ok"] and old.get(r["id"]) is False]
        worse = [r["id"] for r in results if not r["ok"] and old.get(r["id"]) is True]
        print(f"\n[{args.compare}와 비교] 좋아짐 {len(better)}개 {better}\n나빠짐 {len(worse)}개 {worse}")


if __name__ == "__main__":
    sys.exit(main())
