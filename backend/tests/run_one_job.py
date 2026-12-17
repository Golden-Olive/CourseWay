"""실제 데이터로 직업 1개만 돌려보기
흐름: 직업 → [A] 직무 목록 → 직무마다 [B] CRAG로 관련 과목 → (메모리에 저장)

- 데이터: 팀원 그래프 결과(output/export, 없으면 export/sample)
- LLM: OpenAI (backend/.env의 OPENAI_API_KEY) → 비용 발생
- 결과는 메모리에만 저장 (DB에 안 씀), --out을 주면 JSON 파일로도 저장

backend 폴더에서 실행:
    python -m tests.run_one_job --job "인공지능 개발자" --dry-run   # LLM 없이 직무와 그래프 근거만 확인 (무료)
    python -m tests.run_one_job --job "인공지능 개발자"             # 실제 실행
    python -m tests.run_one_job --job "인공지능 개발자" --finder crag --linker graph
    python -m tests.run_one_job --job "인공지능 개발자" --out result.json
"""
import argparse
import json
import logging
from dataclasses import asdict
from pathlib import Path

from app.batch.build_links import build_job_builder
from app.batch.config import BATCH_CONFIG, RetrievalMode
from app.batch.duty_finder import FallbackDutyFinder, GraphDutyFinder, RequiredUnitDutyFinder
from app.batch.duty_linker import DutyLinker
from app.batch.job_builder import JobRoadmapBuilder
from app.crag.config import CRAGConfig
from app.crag.graph_retriever import GraphRetriever
from app.crag.llm import OpenAILLM
from app.repositories.graph_repository import get_graph

from .graph_roadmap_repository import GraphRoadmapRepository


# ======================================================================
# --dry-run: LLM 없이 [A] 직무와 [B] 그래프 근거만 보여줌 (무료)
# ======================================================================
def dry_run(graph, job, config: CRAGConfig) -> None:
    print("\n=== [A] 직업 → 직무 (LLM 없음) ===")
    duties = FallbackDutyFinder(GraphDutyFinder(graph), RequiredUnitDutyFinder(graph)).find_duties(job)
    retriever = GraphRetriever(graph, top_k=config.graph_top_k)
    for d in duties:
        docs = retriever.retrieve(DutyLinker.QUESTION.format(duty=d.name))
        print(f"\n=== [B] 직무 {d.name}: 그래프 근거 {len(docs)}개 ===")
        for i, doc in enumerate(docs, 1):
            print(f"  [{i}] {doc.content}")


# ======================================================================
# 실제 실행 결과 출력: 직업 → 직무 → 과목
# ======================================================================
def print_result(repo, job, report) -> dict:
    courses = {c.id: c.name for c in repo.list_courses()}
    out = {"job": job.name, "duties": []}
    print(f"\n=== 결과: {job.name} ===")
    for duty in repo.list_job_duties(job.id):
        links = sorted(repo.list_links(duty_ids=[duty.id]), key=lambda l: -l.weight)
        print(f"  직무 {duty.name} (연관 점수 {duty.relevance}) → 과목 {len(links)}개")
        for l in links:
            print(f"    - {courses.get(l.course_id, l.course_id)} / 능력단위 {l.ncs_unit} / 기여도 {l.weight:.4f} / {l.source}·{l.status}")
        out["duties"].append({
            "duty": duty.name,
            "relevance_score": duty.relevance,
            "courses": [{"course": courses.get(l.course_id, l.course_id), **asdict(l)} for l in links],
        })
    print(f"\n요약: 직무 {len(report.duties)}, 새로 분석 {len(report.processed)}, 실패 {len(report.failed)} {report.failed or ''}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="실제 데이터로 직업 1개 돌려보기")
    parser.add_argument("--job", required=True, help="그래프에 있는 직업 이름 (예: 인공지능 개발자)")
    parser.add_argument("--finder", choices=[m.value for m in RetrievalMode], help="[A] 방식 (기본: BATCH_CONFIG)")
    parser.add_argument("--linker", choices=[m.value for m in RetrievalMode], help="[B] 방식 (기본: BATCH_CONFIG)")
    parser.add_argument("--dry-run", action="store_true", help="LLM 없이 직무와 그래프 근거만 확인")
    parser.add_argument("--out", type=Path, help="결과를 JSON으로 저장할 경로")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    config = CRAGConfig()
    graph = get_graph()
    repo = GraphRoadmapRepository(graph)
    job = repo.find_job(args.job)
    if job is None:
        raise SystemExit(f"그래프에 없는 직업입니다: {args.job}")

    if args.dry_run:
        dry_run(graph, job, config)
        return

    finder_mode = RetrievalMode(args.finder) if args.finder else BATCH_CONFIG.duty_finder
    linker_mode = RetrievalMode(args.linker) if args.linker else BATCH_CONFIG.duty_linker
    print(f"[설정] [A] {finder_mode.value} / [B] {linker_mode.value} / 모델 {config.llm_model}")
    llm = OpenAILLM(model=config.llm_model)
    builder = build_job_builder(repo, config, llm, graph, finder_mode, linker_mode)   # 배치와 같은 조립 (추천 트랙 포함)
    report = builder.ensure(job)
    out = print_result(repo, job, report)
    if args.out:
        args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"결과 저장: {args.out}")


if __name__ == "__main__":
    main()
