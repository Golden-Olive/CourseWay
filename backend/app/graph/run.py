"""embed → retrieve → judge → aggregate → export 를 순서대로 실행한다(뼈대 output/nodes, output/edges는 이미 만들어져 있어야 함).

실행(backend/ 에서):
  python -m app.graph.run                    # 5단계 전부
  python -m app.graph.run --test --yes       # 시험 모드, judge 확인 생략
  python -m app.graph.run --from judge       # judge부터
  python -m app.graph.run --only export      # export만
"""
from .pipeline import MAIN_STEPS, run_pipeline

if __name__ == "__main__":
    run_pipeline(MAIN_STEPS, "embed → retrieve → judge → aggregate → export 실행 (뼈대 단계 제외)")
