"""데이터 사전 준비 파이프라인 (오프라인, 예전 이름 run_pipeline): 지식그래프 → 직업 목록 → 기본 데이터 → 직무 목록 파일 → 검색 색인
로드맵은 여기서 만들지 않음 → 상상로드 서비스가 요청 때 실시간으로 (app/roadmap/service.py)

순서 (기본: 1~5)
1. graph : python -m app.graph.run_all           (input 전체로 지식그래프 만들기, OpenAI 비용 → judge·verify 전에 y/N 물음)
2. jobs  : python -m app.job_import --no-llm     (직업·직업 분야를 DB에 넣기)
3. base  : python -m app.batch.base_data         (직무·과목·트랙(kind)·이수구분·권장 학기·선수 과목 전체를 DB에 넣기)
                                                  * 과목 설명 요약에 LLM 사용 (이미 요약한 과목은 캐시)
4. duties: python -m app.batch.job_duty_list     (직업 → 필요한 직무 목록 확인용 파일, NCS 매핑, AI 없음)
                                                  * DB(job_duties)에는 직업 분석이 [A] 직무 찾기 직후 저장함
5. index : python -m app.search.index_build     (검색 색인: 과목 별칭 사전(LLM) + 이름 임베딩)
(선택) warm: python -m app.batch.build_links     (직업 분석만 미리: 직무 → 과목(CRAG) → 트랙 세트 + 이유, 로드맵은 안 만듦)
                                                  * --warm을 붙이거나 --only warm 일 때만. 안 돌려도 요청 때 똑같이 분석함
                                                  * 직업 1개 약 45초 (181개면 약 2시간 15분), AI 비용 발생

테스트 모드 (--test)
- 그래프: run_all --test (시드 42로 고른 과목 30개만, output/export/sample)
- warm: --job으로 직업을 고르거나, 안 고르면 시험 그래프에 있는 직업만 (--graph-only)
- 기본 데이터 전체 적재(base)와 검색 색인(index)은 건너뜀. 넣고 싶으면 --only base / --only index

- 각 단계는 원래 명령을 그대로 하위 프로세스로 실행 (따로 실행해도 됨)
- 한 단계가 실패하면 거기서 멈춤

backend 폴더에서 실행 (자주 쓰는 4가지):
    python -m app.data_pipeline --warm                             # 전부: 지식그래프 → 데이터 저장 → 직업 전부 미리 분석
    python -m app.data_pipeline                                    # warm 빼고: 지식그래프 → 데이터 저장
    python -m app.data_pipeline --from jobs --warm                 # 지식그래프 빼고: 데이터 저장 → 직업 전부 미리 분석
    python -m app.data_pipeline --from jobs                        # 지식그래프·warm 빼고: 데이터 저장만
그 밖:
    python -m app.data_pipeline --test                             # 테스트: 시험 그래프 → 직업 목록 → 직무 목록 파일
    python -m app.data_pipeline --test --warm --job "인공지능 개발자"   # 테스트 + 직업 1개 미리 분석
    python -m app.data_pipeline --only warm --sample 5             # 그래프는 그대로 두고 랜덤 5개만 미리 분석
    python -m app.data_pipeline --test --from jobs                 # 그래프는 건너뛰고 직업 목록부터
    python -m app.data_pipeline --only duties                      # 직업별 직무 목록 확인용 파일 만들기
    python -m app.data_pipeline --yes                              # 그래프 단계의 y/N 질문 없이
    python -m app.data_pipeline --dry-run --test                   # 실행할 명령만 보여 주고 끝
"""
import argparse
import subprocess
import sys
import time

from app.helpers.config import BACKEND_DIR

PREPARE = ["graph", "jobs", "base", "duties", "index"]   # 데이터 준비 (기본)
STEPS = PREPARE + ["warm"]                                # warm은 선택
STEP_NAMES = {"graph": "지식그래프 만들기", "jobs": "직업 목록 넣기",
              "base": "기본 데이터 전체 적재 (직무·과목·트랙·학기·선수 과목)",
              "duties": "직업별 필요한 직무 목록 확인용 파일 (NCS 매핑, AI 없음)",
              "index": "검색 색인 만들기 (별칭 사전 + 이름 임베딩, 검색용)",
              "warm": "직업 분석 미리 해 두기 (직무 → 과목 → 트랙 세트 + 이유, 로드맵은 요청 때)"}


def build_commands(args) -> dict[str, list[str]]:
    """단계 → 실행할 명령 (python -m ...)"""
    graph = ["app.graph.run_all"] + (["--test"] if args.test else []) + (["--yes"] if args.yes else [])
    warm = ["app.batch.build_links"]
    if args.job:
        warm += ["--job", args.job]
    if args.sample:
        warm += ["--sample", str(args.sample)] + (["--seed", str(args.seed)] if args.seed is not None else [])
    elif args.graph_only or (args.test and not args.job):
        warm += ["--graph-only"]      # 테스트 모드는 시험 그래프에 있는 직업만 (나머지는 직무를 못 찾음)
    if args.finder:
        warm += ["--finder", args.finder]
    if args.linker:
        warm += ["--linker", args.linker]
    return {
        "graph": graph,
        "jobs": ["app.job_import", "--no-llm"],
        "base": ["app.batch.base_data"],
        "duties": ["app.batch.job_duty_list"],
        "index": ["app.search.index_build"],
        "warm": warm,
    }


def selected_steps(args) -> list[str]:
    if args.only:
        return [args.only]
    steps = STEPS if args.warm else PREPARE
    if args.from_step:
        steps = steps[steps.index(args.from_step):] if args.from_step in steps else [args.from_step]
    if args.test:
        steps = [s for s in steps if s not in ("base", "index")]     # 테스트 모드는 전체 적재·검색 색인 안 함
    return list(steps)


def main() -> None:
    p = argparse.ArgumentParser(description="데이터 준비 (지식그래프 → 직업 목록 → 기본 데이터 → 검색 색인), 로드맵은 실시간")
    p.add_argument("--test", action="store_true",
                   help="테스트 모드: 시험 그래프(과목 30개) + (warm이면) 그 그래프에 있는 직업만")
    p.add_argument("--warm", action="store_true", help="마지막에 직업 분석 미리 해 두기 (선택, AI 비용)")
    p.add_argument("--job", help="warm: 직업 1개만 (예: 인공지능 개발자)")
    p.add_argument("--graph-only", action="store_true", help="warm: 그래프에 있는 직업만")
    p.add_argument("--sample", type=int, metavar="N", help="warm: 그래프에 있는 직업 중 랜덤 N개만")
    p.add_argument("--seed", type=int, help="warm: --sample의 랜덤 시드 (같은 시드 = 같은 직업)")
    p.add_argument("--finder", choices=["graph", "crag"], help="warm: [A] 방식 (없으면 app/batch/config.py 값)")
    p.add_argument("--linker", choices=["graph", "crag"], help="warm: [B] 방식 (없으면 app/batch/config.py 값)")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--from", dest="from_step", choices=STEPS, help="이 단계부터 끝까지")
    group.add_argument("--only", choices=STEPS, help="이 단계 하나만")
    p.add_argument("--yes", action="store_true", help="그래프 단계의 확인 질문(y/N)을 하지 않음")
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
            print(f"  이 단계부터 다시: python -m app.data_pipeline --from {step} ...")
            sys.exit(result.returncode)
        done.append((step, took))

    print("\n===== [파이프라인] 끝 =====")
    for step, took in done:
        print(f"  {STEP_NAMES[step]}: {took:.0f}초")
    if "warm" in steps:
        print("  결과 파일: output/roadmap/직업이름.json  (로드맵 확인: python -m tests.combo_viewer)")
    if "duties" in steps:
        print("  직무 목록: output/job_duties/job_duties.csv (엑셀), job_duties.json")
    print("  로드맵은 상상로드 서비스가 요청 때 만듦 (테스트: python -m tests.combo_viewer)")


if __name__ == "__main__":
    main()
