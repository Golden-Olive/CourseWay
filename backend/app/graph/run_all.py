"""뼈대 만들기(build_ncs → build_courses → make_chunks)부터 embed → retrieve → judge → aggregate → export 까지 전부 실행한다.

실행(backend/ 에서):
  python -m app.graph.run_all                      # 전부
  python -m app.graph.run_all --test --yes         # 시험 모드, judge 확인 생략
  python -m app.graph.run_all --from embed         # embed부터(= run 과 같음)
  python -m app.graph.run_all --only make_chunks   # 한 단계만
"""
from .pipeline import MAIN_STEPS, SKELETON_STEPS, run_pipeline

if __name__ == "__main__":
    run_pipeline(SKELETON_STEPS + MAIN_STEPS, "뼈대 만들기 → embed → retrieve → judge → aggregate → export 전부 실행")
