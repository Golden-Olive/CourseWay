"""assign_fields → embed → retrieve → judge → verify → aggregate → export 를 순서대로 실행한다(뼈대 output/nodes, output/edges는 이미 만들어져 있어야 함).

assign_fields, judge, verify는 OpenAI 호출 비용이 들어서, 각 단계 전에 --dry-run 결과를 보여 주고 계속할지 묻는다(--yes로 생략).

실행(backend/ 에서):
  python -m app.graph.run                    # 7단계 전부
  python -m app.graph.run --test --yes       # 시험 모드(시드 42로 고른 30과목), 확인 생략 (assign_fields도 일부 과목만)
  python -m app.graph.run --test --sample-size 10   # 시험 과목 수를 10개로(기본 30)
  python -m app.graph.run --courses A B C    # 지정한 과목만(자동으로 시험 모드, --sample-size보다 우선)
  python -m app.graph.run --from judge       # judge부터
  python -m app.graph.run --only export      # export만
"""
from .pipeline import MAIN_STEPS, run_pipeline

if __name__ == "__main__":
    run_pipeline(MAIN_STEPS, "assign_fields → embed → retrieve → judge → verify → aggregate → export 실행 (뼈대 단계 제외)")
