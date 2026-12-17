"""뼈대 만들기(build_ncs → build_courses → make_chunks → build_fields)부터 assign_fields → embed → retrieve → judge → verify → aggregate → export 까지 전부 실행한다.

assign_fields, judge, verify는 OpenAI 호출 비용이 들어서, 각 단계 전에 --dry-run 결과를 보여 주고 계속할지 묻는다(--yes로 생략).

실행(backend/ 에서):
  python -m app.graph.run_all                      # 전부
  python -m app.graph.run_all --test --yes         # 시험 모드(시드 42로 고른 30과목), 확인 생략
  python -m app.graph.run_all --test --sample-size 10   # 시험 과목 수를 10개로(기본 30)
  python -m app.graph.run_all --courses A B C      # 지정한 과목만(자동으로 시험 모드, --sample-size보다 우선)
  python -m app.graph.run_all --from embed         # embed부터(= run 과 같음)
  python -m app.graph.run_all --only make_chunks   # 한 단계만
"""
from .pipeline import MAIN_STEPS, SKELETON_STEPS, run_pipeline

if __name__ == "__main__":
    run_pipeline(SKELETON_STEPS + MAIN_STEPS, "뼈대 만들기 → assign_fields → embed → retrieve → judge → verify → aggregate → export 전부 실행")
