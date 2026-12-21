"""전체 파이프라인 한 번에 실행: 지식그래프 → 직업 목록 → 직업별 직무 목록 → 배치(CRAG → 로드맵 → DB 저장)

순서
1. graph : python -m app.graph.run_all           (input 전체로 지식그래프 만들기, OpenAI 비용 → judge·verify 전에 y/N 물음)
2. jobs  : python -m app.job_import --no-llm     (직업·직업 분야를 DB에 넣기)
3. base  : python -m app.batch.base_data         (직무·과목·트랙·이수구분·권장 학기·선수 과목 전체를 DB에 넣기, 검색용)
                                                  * 과목 설명 요약에 LLM 사용 (이미 요약한 과목은 캐시)
4. duties: python -m app.batch.job_duty_list     (직업 → 필요한 직무 목록, NCS 매핑 파일, AI 없음)
                                                  * 확인용 파일 output/job_duties/job_duties.csv · .json
                                                  * DB 저장은 --save-duties를 붙였을 때만 (표는 팀원이 만들 예정)
5. index : python -m app.search.index_build     (검색 색인: 과목 별칭 사전(LLM) + 이름 임베딩, 약 1센트 미만, 이미 만든 별칭은 다시 안 만듦)
6. batch : python -m app.batch.build_links       (DB 직업 전부: 직무 → 과목 → 로드맵 → DB 저장 + output/roadmap/직업이름.json)

테스트 모드 (--test)
- 그래프: run_all --test (시드 42로 고른 과목 30개만, output/export/sample)
- 배치: --job으로 직업을 고르거나, 안 고르면 시험 그래프에 있는 직업만 (--graph-only)
- 기본 데이터 전체 적재(base)와 검색 색인(index)은 건너뜀 (배치가 필요한 것만 넣음). 넣고 싶으면 --only base / --only index

- 각 단계는 원래 명령을 그대로 하위 프로세스로 실행 (기존 코드는 안 바뀜, 따로 실행해도 됨)
- 한 단계가 실패하면 거기서 멈춤

backend 폴더에서 실행:
    python -m app.run_pipeline                                    # 전체: input 전체 그래프 → 직업 전부 → 로드맵 전부
    python -m app.run_pipeline --test                             # 테스트: 시험 그래프 → 그 그래프에 있는 직업만
    python -m app.run_pipeline --test --job "인공지능 개발자"      # 테스트: 직업 1개
    python -m app.run_pipeline --test --sample 5                  # 테스트: 시험 그래프의 직업 중 랜덤 5개
    python -m app.run_pipeline --only batch --sample 5            # 그래프는 그대로 두고 랜덤 5개만 배치
    python -m app.run_pipeline --test --from jobs --job "UI/UX 개발자"   # 그래프는 건너뛰고 직업 목록부터
    python -m app.run_pipeline --only batch --job "UI/UX 개발자"  # 배치만
    python -m app.run_pipeline --only duties                      # 직업별 직무 목록 파일만 만들기 (DB 저장 안 함)
    python -m app.run_pipeline --only duties --save-duties        # 직업별 직무 목록을 DB에도 저장
    python -m app.run_pipeline --yes                              # 그래프 단계의 y/N 질문 없이
    python -m app.run_pipeline --dry-run --test                   # 실행할 명령만 보여 주고 끝
"""
import argparse
import subprocess
import sys
import time

from app.helpers.config import BACKEND_DIR

STEPS = ["graph", "jobs", "base", "duties", "index", "batch"]
STEP_NAMES = {"graph": "지식그래프 만들기", "jobs": "직업 목록 넣기",
              "base": "기본 데이터 전체 적재 (직무·과목·트랙·학기·선수 과목)",
              "duties": "직업별 필요한 직무 목록 (NCS 매핑, AI 없음)",
              "index": "검색 색인 만들기 (별칭 사전 + 이름 임베딩, 검색용)", "batch": "배치 (CRAG → 로드맵 → DB 저장)"}


def build_commands(args) -> dict[str, list[str]]:
    """단계 → 실행할 명령 (python -m ...)"""
    graph = ["app.graph.run_all"] + (["--test"] if args.test else []) + (["--yes"] if args.yes else [])
    batch = ["app.batch.build_links"]
    if args.job:
        batch += ["--job", args.job]
    if args.sample:
        batch += ["--sample", str(args.sample)] + (["--seed", str(args.seed)] if args.seed is not None else [])
    elif args.graph_only or (args.test and not args.job):
        batch += ["--graph-only"]      # 테스트 모드는 시험 그래프에 있는 직업만 (나머지는 직무를 못 찾음)
    if args.yes:
        batch += ["--yes"]
    if args.no_fill:
        batch += ["--no-fill"]
    if args.finder:
        batch += ["--finder", args.finder]
    if args.linker:
        batch += ["--linker", args.linker]
    return {
        "graph": graph,
        "jobs": ["app.job_import", "--no-llm"],
        "base": ["app.batch.base_data"],
        "duties": ["app.batch.job_duty_list"] + (["--save"] if args.save_duties else []),
        "index": ["app.search.index_build"],
        "batch": batch,
    }


def selected_steps(args) -> list[str]:
    if args.only:
        return [args.only]
    steps = STEPS[STEPS.index(args.from_step):] if args.from_step else list(STEPS)
    if args.test:
        steps = [s for s in steps if s not in ("base", "index")]     # 테스트 모드는 전체 적재·검색 색인 안 함 (배치가 필요한 것만 넣음)
    return steps


def main() -> None:
    p = argparse.ArgumentParser(description="지식그래프 → 직업 목록 → 배치를 한 번에 실행")
    p.add_argument("--test", action="store_true",
                   help="테스트 모드: 시험 그래프(과목 30개) + 그 그래프에 있는 직업만 (--job이 있으면 그 직업만)")
    p.add_argument("--job", help="배치: 직업 1개만 (예: 인공지능 개발자)")
    p.add_argument("--graph-only", action="store_true", help="배치: 그래프에 있는 직업만")
    p.add_argument("--sample", type=int, metavar="N", help="배치: 그래프에 있는 직업 중 랜덤 N개만")
    p.add_argument("--seed", type=int, help="배치: --sample의 랜덤 시드 (같은 시드 = 같은 직업)")
    p.add_argument("--finder", choices=["graph", "crag"], help="배치: [A] 방식 (없으면 app/batch/config.py 값)")
    p.add_argument("--linker", choices=["graph", "crag"], help="배치: [B] 방식 (없으면 app/batch/config.py 값)")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--from", dest="from_step", choices=STEPS, help="이 단계부터 끝까지")
    group.add_argument("--only", choices=STEPS, help="이 단계 하나만")
    p.add_argument("--yes", action="store_true", help="그래프 단계와 빈 학기 채우기의 확인 질문(y/N)을 하지 않음")
    p.add_argument("--no-fill", action="store_true", help="배치: 빈 학기 채우기를 하지 않음")
    p.add_argument("--save-duties", action="store_true", help="직무 목록 단계: DB에도 저장 (기본: 확인용 파일만)")
    p.add_argument("--dry-run", action="store_true", help="실행할 명령만 보여 주고 끝")
    args = p.parse_args()

    commands = build_commands(args)
    steps = selected_steps(args)
    print(f"[파이프라인] {'테스트 모드' if args.test else '전체'}: {' → '.join(STEP_NAMES[s] for s in steps)}")
    for i, step in enumerate(steps, 1):
        print(f"  {i}. python -m {' '.join(commands[step])}")
    if args.dry_run:
        return

    done: list[tuple[str, float]] = []
    for i, step in enumerate(steps, 1):
        print(f"\n===== [{i}/{len(steps)}] {STEP_NAMES[step]} =====", flush=True)
        start = time.time()
        result = subprocess.run([sys.executable, "-m", *commands[step]], cwd=BACKEND_DIR)
        took = time.time() - start
        if result.returncode != 0:
            print(f"\n[파이프라인] '{STEP_NAMES[step]}' 단계에서 실패 (종료 코드 {result.returncode}, {took:.0f}초) → 멈춤")
            print(f"  이 단계부터 다시: python -m app.run_pipeline --from {step} ...")
            sys.exit(result.returncode)
        done.append((step, took))

    print("\n===== [파이프라인] 끝 =====")
    for step, took in done:
        print(f"  {STEP_NAMES[step]}: {took:.0f}초")
    if "batch" in steps:
        print("  결과 파일: output/roadmap/직업이름.json  (보기: start tests/roadmap_viewer.html)")
    if "duties" in steps:
        print("  직무 목록: output/job_duties/job_duties.csv (엑셀), job_duties.json")


if __name__ == "__main__":
    main()
