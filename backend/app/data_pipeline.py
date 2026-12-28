"""데이터 사전 준비 파이프라인 (오프라인, 예전 이름 run_pipeline): 지식그래프 → DB 기준 데이터 적재 → 기본 데이터 보충 → 직무 목록 파일 → 검색 색인
--warm이면 직업 분석 → 빈 연결 채우기 → 트랙 세트 → 추천 이유 → 로드맵까지 전부 미리 저장 (안 하면 요청 때 실시간)

순서 (기본: 1~11, --warm이면 12~17까지)
1. graph      : python -m app.graph.run_all       (input 전체로 지식그래프 만들기, OpenAI 비용 → judge·verify 전에 y/N 물음)
2. jobs       : python -m app.job_import          (직업·직업 분야 → jobs, job_fields)
                                                   * 분야 설명이 비어 있는 분야만 LLM으로 만듦 (테스트 모드는 --no-llm)
3. tracks     : python -m app.track_import        (학부·트랙 → departments, tracks(코드·kind), input/hansung_depts_tracks.csv)
4. courses    : python -m app.course_import       (과목·이수구분·계획서 → courses, course_tracks, course_sections, input/courses.json)
                                                   * 트랙 코드를 가리키므로 tracks 다음
5. ncs_duties : python -m app.duty_import         (NCS 직무 → ncs_duties)
6. ncs_common : python -m app.competency_import   (직업공통능력 영역·하위능력·요소 → ncs_competency_*, input/ncs_common_competency.csv)
7. programs   : python -m app.program_import      (비교과 → programs, program_competencies, input/hsportal_programs.csv)
8. students   : python -m app.user_import         (데모 학생·직무분석 → users, user_*, input/students_fake.json · job_analysis_fake.json)
                                                   * 과목·트랙·비교과를 가리키므로 3~7 다음
   * 3~8은 팀원 적재 명령 (AI 없음, 원천 파일 그대로)
9. base       : python -m app.batch.base_data     (위에 없는 것만 보충: 과목 설명 요약(LLM, 캐시) · 권장 학기 · 선수 과목)
10. duties    : python -m app.batch.job_duty_list (직업 → 필요한 직무 목록 확인용 파일, NCS 매핑, AI 없음)
                                                   * DB(job_duties)에는 직업 분석이 [A] 직무 찾기 직후 저장함
11. index     : python -m app.search.index_build  (검색 색인: 과목 별칭 사전(LLM) + 이름 임베딩)
--- 아래는 --warm일 때만 (또는 --only 단계) ---
12. warm      : python -m app.batch.build_links     (직업 분석: 직무 → 과목(CRAG) → 트랙 세트 + 이유, AI 비용)
13. fill      : python -m app.batch.fill_gaps all --save   (남은 빈 곳: 직무 0개 직업, 과목 0개 직무, AI 비용)
14. sets      : python -m app.batch.sync_combos --save     (직업이 전부 분석된 뒤의 직무-과목으로 트랙 세트 다시 맞춤, AI 없음)
15. trackjobs : python -m app.batch.prebuild trackjobs     (트랙 선택 → 직업 추천 + 이유, AI 비용)
16. roadmaps  : python -m app.batch.prebuild roadmaps      (모든 (직업, 트랙 세트) 로드맵 1~7단계 저장, AI 비용)
                                                  * 저장한 것은 건너뜀 → 끊겨도 다시 실행하면 이어서 함
                                                  * 개수·비용만 보기: python -m app.batch.prebuild roadmaps --dry-run
17. competency: python -m app.competency.build      (비교과 ↔ 직업공통능력, 직업 ↔ 직업공통능력 사전 저장)
                                                  * 먼저 필요: python -m app.competency_import, python -m app.program_import
* 해시값은 따로 저장하지 않음: 직업 코드 + 트랙 코드로 항상 같은 값이 계산됨 (user_roadmaps는 사용자가 열 때 저장)

테스트 모드 (--test)
- 그래프: run_all --test (시드 42로 고른 과목 30개만, output/export/sample)
- fill·sets·trackjobs·roadmaps는 --test·--job·--sample·--graph-only일 때 건너뜀 (전체 직업이 대상이라서)
- warm: --job으로 직업을 고르거나, 안 고르면 시험 그래프에 있는 직업만 (--graph-only)
- 기본 데이터 보충(base)과 검색 색인(index)은 건너뜀 (LLM 비용). 넣고 싶으면 --only base / --only index
- DB 기준 데이터 적재(3~8)는 AI가 없어서 테스트 모드에서도 함

- 각 단계는 원래 명령을 그대로 하위 프로세스로 실행 (따로 실행해도 됨)
- 한 단계가 실패하면 거기서 멈춤

backend 폴더에서 실행 (자주 쓰는 4가지):
    python -m app.data_pipeline --warm                             # 전부: 지식그래프 → 데이터 저장 → 분석·로드맵·직업공통능력 사전 저장
    python -m app.data_pipeline                                    # warm 빼고: 지식그래프 → 데이터 저장
    python -m app.data_pipeline --from jobs --warm                 # 지식그래프 빼고: 데이터 저장 → 분석·로드맵·직업공통능력 사전 저장
    python -m app.data_pipeline --from jobs                        # 지식그래프·warm 빼고: 데이터 저장만
    (데이터 저장 = 직업 → 학부·트랙 → 과목 → 직무 → 직업공통능력 → 비교과 → 데모 학생 → 기본 데이터 보충 → 직무 목록 파일 → 검색 색인)
그 밖:
    python -m app.data_pipeline --test                             # 테스트: 시험 그래프 → 직업 목록 → 직무 목록 파일
    python -m app.data_pipeline --test --warm --job "인공지능 개발자"   # 테스트 + 직업 1개 미리 분석
    python -m app.data_pipeline --only warm --sample 5             # 그래프는 그대로 두고 랜덤 5개만 미리 분석
    python -m app.data_pipeline --test --from jobs                 # 그래프는 건너뛰고 직업 목록부터
    python -m app.data_pipeline --only duties                      # 직업별 직무 목록 확인용 파일 만들기
    python -m app.data_pipeline --from tracks                      # 그래프·직업은 그대로 두고 학부·트랙 적재부터 끝까지
    python -m app.data_pipeline --only competency                  # 비교과·직업 ↔ 직업공통능력만 미리 저장
    python -m app.data_pipeline --yes                              # 그래프 단계의 y/N 질문 없이
    python -m app.data_pipeline --dry-run --test                   # 실행할 명령만 보여 주고 끝
"""
import argparse
import os
import subprocess
import sys
import time
from datetime import datetime

from app.helpers.config import BACKEND_DIR
from app.helpers.failure_log import ENV_NAME, LOG_DIR

IMPORTS = ["tracks", "courses", "ncs_duties", "ncs_common", "programs", "students"]   # 팀원 적재 명령 (원천 파일 → DB, AI 없음)
PREPARE = ["graph", "jobs", *IMPORTS, "base", "duties", "index"]       # 데이터 준비 (기본)
FULL_ONLY = ["fill", "sets", "trackjobs", "roadmaps"]        # 전체 직업이 대상인 사전 저장 (시험·일부 실행이면 뺌)
STEPS = PREPARE + ["warm", *FULL_ONLY, "competency"]      # warm부터는 선택 (--warm)
STEP_NAMES = {"graph": "지식그래프 만들기", "jobs": "직업 목록 넣기",
              "tracks": "학부·트랙 적재", "courses": "과목·이수구분·계획서 적재", "ncs_duties": "NCS 직무 적재",
              "ncs_common": "직업공통능력 적재", "programs": "비교과 프로그램 적재",
              "students": "데모 학생·직무분석 적재",
              "base": "기본 데이터 보충 (과목 요약·권장 학기·선수 과목)",
              "duties": "직업별 필요한 직무 목록 확인용 파일 (NCS 매핑, AI 없음)",
              "index": "검색 색인 만들기 (별칭 사전 + 이름 임베딩, 검색용)",
              "warm": "직업 분석 미리 해 두기 (직무 → 과목 → 트랙 세트 + 이유)",
              "fill": "빈 연결 채우기 (직업 → 직무, 직무 → 과목)",
              "sets": "직업별 트랙 세트 맞추기 (AI 없음)",
              "trackjobs": "트랙 선택 → 직업 추천 + 이유 저장",
              "roadmaps": "전체 로드맵 사전 저장 (1~7단계)",
              "competency": "직업공통능력 사전 저장 (비교과 ↔ 능력, 직업 ↔ 능력)"}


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
        "jobs": ["app.job_import"] + (["--no-llm"] if args.test else []),   # 분야 설명(LLM)은 테스트 모드에서만 생략
        "tracks": ["app.track_import"],
        "courses": ["app.course_import"],
        "ncs_duties": ["app.duty_import"],
        "ncs_common": ["app.competency_import"],
        "programs": ["app.program_import"],
        "students": ["app.user_import"],
        "base": ["app.batch.base_data"],
        "duties": ["app.batch.job_duty_list"],
        "index": ["app.search.index_build"],
        "warm": warm,
        "fill": ["app.batch.fill_gaps", "all", "--save"],
        "sets": ["app.batch.sync_combos", "--save"],
        "trackjobs": ["app.batch.prebuild", "trackjobs"],
        "roadmaps": ["app.batch.prebuild", "roadmaps"] + (["--job", args.job] if args.job else []),
        "competency": ["app.competency.build"] + (["--job", args.job] if args.job else []),
    }


def selected_steps(args) -> list[str]:
    if args.only:
        return [args.only]
    steps = STEPS if args.warm else PREPARE
    if args.from_step:
        steps = steps[steps.index(args.from_step):] if args.from_step in steps else [args.from_step]
    if args.test:
        steps = [s for s in steps if s not in ("base", "index")]     # 테스트 모드는 기본 데이터 보충·검색 색인 안 함 (LLM 비용)
    if args.test or args.job or args.sample or args.graph_only:
        steps = [s for s in steps if s not in FULL_ONLY]
    return list(steps)


def print_failures(path) -> None:
    """이번 실행에서 쌓인 실패 건수와 파일 위치"""
    if not path.exists():
        print("  실패 기록: 없음")
        return
    with open(path, encoding="utf-8") as f:
        count = sum(1 for _ in f)
    print(f"  실패 기록: {count}건 → {path}")


def main() -> None:
    p = argparse.ArgumentParser(description="데이터 준비 (지식그래프 → 기본 데이터 → 검색 색인, --warm이면 로드맵까지 사전 저장)")
    p.add_argument("--test", action="store_true",
                   help="테스트 모드: 시험 그래프(과목 30개) + (warm이면) 그 그래프에 있는 직업만")
    p.add_argument("--warm", action="store_true", help="분석·채우기·추천 이유·로드맵·직업공통능력까지 전부 미리 저장 (선택, AI 비용)")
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

    failures = LOG_DIR / f"failures_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    env = {**os.environ, ENV_NAME: str(failures)}
    done: list[tuple[str, float]] = []
    for i, step in enumerate(steps, 1):
        print(f"\n===== [{i}/{len(steps)}] {STEP_NAMES[step]} =====", flush=True)
        start = time.time()
        result = subprocess.run([sys.executable, "-m", *commands[step]], cwd=BACKEND_DIR, env=env)
        took = time.time() - start
        if result.returncode != 0:
            print(f"\n[파이프라인] '{STEP_NAMES[step]}' 단계에서 실패 (종료 코드 {result.returncode}, {took:.0f}초) → 멈춤")
            print(f"  이 단계부터 다시: python -m app.data_pipeline --from {step} ...")
            print_failures(failures)
            sys.exit(result.returncode)
        done.append((step, took))

    print("\n===== [파이프라인] 끝 =====")
    for step, took in done:
        print(f"  {STEP_NAMES[step]}: {took:.0f}초")
    print_failures(failures)
    if "warm" in steps:
        print("  결과 파일: output/roadmap/직업이름.json  (로드맵 확인: python -m tests.combo_viewer)")
    if "duties" in steps:
        print("  직무 목록: output/job_duties/job_duties.csv (엑셀), job_duties.json")
    if "roadmaps" not in steps:
        print("  저장 안 한 로드맵은 상상로드 서비스가 요청 때 만듦 (테스트: python -m tests.combo_viewer)")


if __name__ == "__main__":
    main()
