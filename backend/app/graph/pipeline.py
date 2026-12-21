"""단계별 실행을 순서대로 묶는 공통 로직. run.py와 run_all.py가 함께 쓴다.

각 단계는 하위 프로세스(python -m app.graph.단계)로 실행한다. 기존 모듈이 argparse와 sys.exit를 쓰기 때문에
함수를 직접 부르면 한 단계의 종료가 전체를 끊거나 인자가 섞일 수 있어 프로세스를 나눈다.
이어서 하기(이미 만든 결과를 재사용)는 embed, assign_fields, judge, verify만 지원한다. 나머지 단계는 다시 만들어 덮어쓰며, 여기서는 건너뛰기를 따로 판단하지 않는다.
"""
import argparse
import subprocess
import sys

from app.helpers.config import BACKEND_DIR   # python -m app.graph.xxx 를 실행할 위치(backend/)

SKELETON_STEPS = ["build_ncs", "build_courses", "build_departments", "make_chunks", "build_fields"]
MAIN_STEPS = ["assign_fields", "embed", "retrieve", "judge", "verify", "aggregate", "export"]
TEST_STEPS = {"retrieve", "judge", "verify", "aggregate", "export"}          # --test를 받는 단계
NOTHING_TO_DO = 3   # build_fields·assign_fields가 "입력 파일이 없거나 새로 호출할 게 없음"으로 끝낼 때의 종료 코드(실패 아님)
DEFAULT_TEST_COURSES = 30                                                    # --test만 줬을 때 assign_fields가 고르는 과목 수


def run_module(step, extra=()):
    """한 단계를 하위 프로세스로 실행하고 종료 코드를 돌려준다."""
    cmd = [sys.executable, "-m", f"app.graph.{step}", *extra]
    print(f"\n=== [{step}] {' '.join(cmd[1:])} ===", flush=True)
    return subprocess.run(cmd, cwd=BACKEND_DIR).returncode


def fail(step, code):
    print(f"\n[중단] '{step}' 단계에서 실패했습니다(종료 코드 {code}). 원인을 해결한 뒤 "
          f"--from {step} 로 이 단계부터 다시 실행하세요. 앞 단계는 다시 하지 않습니다. "
          f"이어서 하기는 embed, assign_fields, judge, verify만 되고, 나머지 단계는 다시 만들어 덮어씁니다.", flush=True)
    sys.exit(code or 1)


PAID_STEPS = ["assign_fields", "judge", "verify"]   # OpenAI 호출 비용이 드는 단계(실행 전에 --dry-run 결과를 보여 주고 묻는다)


def step_extra(step, args):
    """단계에 넘길 옵션(--test, --courses, --sample-size)을 정한다."""
    if step == "assign_fields":   # 시험 모드면 일부 과목만(결과는 _test 파일), 아니면 전체
        if args.courses:
            return ["--courses", *args.courses]
        if args.sample_size is not None:
            return ["--sample-size", str(args.sample_size)]
        return ["--sample-size", str(DEFAULT_TEST_COURSES)] if args.test else []
    extra = ["--test"] if args.test and step in TEST_STEPS else []
    if step == "retrieve" and args.courses:
        extra = ["--courses", *args.courses]   # retrieve는 --courses가 있으면 시험 파일에 저장
    elif step == "retrieve" and args.sample_size is not None:
        extra = ["--test", "--sample-size", str(args.sample_size)]
    return extra


def confirm_step(step, extra):
    """유료 단계의 --dry-run 결과(호출 수·토큰)를 보여 주고 계속할지 묻는다. 계속하면 True. 새로 호출할 게 없으면 묻지 않는다."""
    code = run_module(step, ["--dry-run", *extra])
    if code == NOTHING_TO_DO:
        return True
    if code != 0:
        fail(f"{step}(--dry-run)", code)
    try:
        ans = input(f"\n위 규모로 {step}(LLM 호출)를 실행할까요? [y/N] ").strip().lower()
    except EOFError:
        ans = ""
    return ans in ("y", "yes", "ㅛ")


def run_pipeline(steps, description):
    """steps 목록을 옵션에 맞게 골라 순서대로 실행한다."""
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--test", action="store_true", help="retrieve, judge, verify, aggregate, export를 시험 모드로 실행")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--from", dest="from_step", choices=steps, metavar="단계명",
                       help="이 단계부터 끝까지 실행 (" + ", ".join(steps) + ")")
    group.add_argument("--only", dest="only_step", choices=steps, metavar="단계명",
                       help="이 단계 하나만 실행")
    ap.add_argument("--yes", action="store_true", help="assign_fields, judge, verify 전에 확인 질문을 하지 않음")
    ap.add_argument("--sample-size", type=int, metavar="N",
                    help="--test로 고르는 과목 수(기본 30, 시드 42 규칙 그대로). 지정하면 시험 모드로 실행. --courses와 같이 쓰면 무시")
    ap.add_argument("--courses", nargs="+", metavar="과목코드",
                    help="처리할 과목코드 목록(retrieve에 넘김). 지정하면 시험 모드(--test)로 실행하고 결과는 _test 파일에 저장")
    args = ap.parse_args()
    if args.sample_size is not None and args.sample_size < 1:
        ap.error("--sample-size는 1 이상이어야 합니다.")
    if args.courses and args.sample_size is not None:
        print("--courses를 지정했으므로 --sample-size는 무시합니다.", flush=True)
        args.sample_size = None
    if (args.courses or args.sample_size is not None) and not args.test:
        args.test = True
        flag = "--courses" if args.courses else "--sample-size"
        print(f"{flag}를 지정해서 시험 모드(--test)로 실행합니다(결과는 _test 파일, export/sample/에 저장).", flush=True)

    if args.only_step:
        selected = [args.only_step]
    elif args.from_step:
        selected = steps[steps.index(args.from_step):]
    else:
        selected = list(steps)
    print("실행할 단계:", " → ".join(selected), "(시험 모드)" if args.test else "", flush=True)

    for step in selected:
        extra = step_extra(step, args)
        if step in PAID_STEPS and not args.yes and not confirm_step(step, extra):
            print(f"{step} 전에 중단했습니다. 계속하려면 --from {step} 로 다시 실행하세요.")
            return
        code = run_module(step, extra)
        if code == NOTHING_TO_DO and step in ("build_fields", "assign_fields"):
            continue   # 분야 입력 CSV가 없으면 이 단계는 건너뜀(나머지 그래프는 그대로 만든다)
        if code != 0:
            fail(step, code)
    print("\n모든 단계가 끝났습니다.")
