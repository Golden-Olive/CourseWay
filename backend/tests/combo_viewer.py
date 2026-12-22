"""상상로드(#78) 눈으로 확인하는 테스트 페이지 — 직업으로 시작 / 트랙으로 시작
실제 코드를 그대로 돌림: 상상로드 서비스(app/roadmap/service.py) 하나만 부름 (조립은 app/roadmap/factory.build_service)

흐름 (화면에서 고름)
[직업으로 시작]
1. 직업 선택 → 실시간 분석 (직업 → 직무 → 직무별 과목, CRAG) — 배치·서버와 같은 조립(build_job_builder)
2. 트랙 세트 전부 + 추천 이유 (TrackComboFinder + ComboExplainer)
3. 세트를 누르면 그때 그 세트의 로드맵 생성 (ComboRoadmapBuilder, 빈 학기 채우기 포함) → 다시 누르면 저장한 것
[트랙으로 시작]
1. 트랙 2개 또는 학과 1개 선택 → 추천 직업 전부 + 추천 이유 (TrackJobFinder 그래프 + TrackJobExplainer)
2. 직업을 누르면 그 직업 분석(직업으로 시작 1과 같음, 했으면 재사용) → (직업, 고른 세트) 로드맵
   → 직업으로 시작에서 같은 세트를 고른 것과 같은 로드맵·같은 저장 자리

- 결과 파일: output/roadmap/직업이름.json (직업으로 시작), output/roadmap/트랙_세트이름.json (트랙으로 시작)
- 저장소: 기본은 그래프 + 메모리 저장소 + 테스트 폴더 output/track_combos_test (DB에 안 씀)
         --db면 실제 DB (job_duties, job_track_matches 양쪽 칸, roadmaps job_rank = 세트 순위)
- LLM·웹 검색 비용이 듦 (직업 분석 CRAG, 세트·직업 추천 이유, 빈 학기 채우기)
- 걸린 시간: app이 단계별로 잰 값(report.timings, roadmap.timings) + 이번 요청 시간
- 비교과 (--db일 때만): 직업을 분석하거나 고르면 직업공통능력 영역 + 영역별 비교과를 같이 보여 줌
  (비교과 추천 API와 같은 서비스, 저장돼 있으면 읽고 없으면 그때 AI로 계산해서 저장)

backend 폴더에서 실행 후 브라우저에서 http://localhost:8300 :
    python -m tests.combo_viewer                        # 그래프 + 메모리 저장소 (DB에 안 씀)
    python -m tests.combo_viewer --db                   # 실제 DB에 저장 (이미 분석·추천한 것은 재사용)
    python -m tests.combo_viewer --no-fill              # 빈 학기 채우기 없이 (LLM·웹 비용 줄이기)
    python -m tests.combo_viewer --job "SW 개발자" --reset   # 그 직업의 저장한 세트·세트 로드맵·직업공통능력을 지우고 시작
"""
import argparse
import json
import logging
import threading
import time
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.batch.result_writer import DEFAULT_RESULT_DIR, _file_name, _job_result
from app.batch.track_jobs import TrackSelectionError
from app.crag.config import CRAGConfig
from app.crag.llm import OpenAILLM
from app.domain.track_combo import combo_key
from app.roadmap.factory import build_service
from app.roadmap.service import JobAnalysisFailed
from app.helpers.config import GRAPH_DIR
from app.repositories.graph_repository import get_graph
from app.repositories.track_catalog import DEPARTMENT, TRACK, load_track_catalog, track_kind
from app.repositories.track_combo_store import JsonTrackComboStore

HTML = Path(__file__).with_name("combo_viewer.html")
TEST_STORE_DIR = GRAPH_DIR / "track_combos_test"


def main() -> None:
    p = argparse.ArgumentParser(description="상상로드 테스트 페이지 (직업으로 시작 / 트랙으로 시작)")
    p.add_argument("--job", help="--reset할 직업 이름")
    p.add_argument("--db", action="store_true", help="실제 DB에 저장 (job_duties, job_track_matches, roadmaps)")
    p.add_argument("--no-fill", action="store_true", help="로드맵의 빈 학기 채우기를 하지 않음")
    p.add_argument("--reset", action="store_true", help="--job 직업의 저장된 세트·세트 로드맵·직업공통능력을 지우고 시작")
    p.add_argument("--port", type=int, default=8300)
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    config = CRAGConfig()
    llm = OpenAILLM(model=config.llm_model)
    graph = get_graph()
    catalog = load_track_catalog()
    base_data = None
    if args.db:
        from app.batch.base_data import BaseDataWriter
        from app.batch.course_summarizer import CourseSummarizer
        from app.repositories.db_track_combo_store import DBTrackComboStore
        from app.repositories.roadmap_repository import create_roadmap_repository
        repo = create_roadmap_repository()
        store = DBTrackComboStore(repo._engine, catalog, repo)
        base_data = BaseDataWriter(summarizer=CourseSummarizer())
    else:
        from .graph_roadmap_repository import GraphRoadmapRepository
        repo, store = GraphRoadmapRepository(graph), JsonTrackComboStore(TEST_STORE_DIR)

    if args.reset:
        job = repo.find_job(args.job or "")
        if job is None:
            raise SystemExit(f"--reset에는 있는 직업 이름을 --job으로 주세요: {args.job}")
        _reset(repo, job.id, args.db)

    # 실제 조립 그대로 (서버·미리 분석 배치와 같은 함수) → 아래에서는 service만 씀
    service = build_service(repo, config, llm, graph, base_data=base_data, combo_store=store,
                            with_filler=not args.no_fill)

    # 비교과 (DB에만 데이터가 있어서 --db일 때만, API와 같은 조립)
    extra = comp_repo = None
    if args.db:
        from app.competency.factory import build_extracurricular_service
        from app.competency.repository import DBCompetencyRepository
        extra = build_extracurricular_service(repo._engine, llm=llm)
        comp_repo = DBCompetencyRepository(repo._engine)

    mode = "db" if args.db else "graph"
    courses = {c.id: c for c in repo.list_courses()}
    lock = threading.Lock()                  # 결과 파일 쓰기 (같은 직업 동시 분석 막기는 service가 함)
    job_data: dict[str, dict] = {}           # 직업 이름 → 직업으로 시작 결과 (파일과 같은 내용)
    set_data: dict[str, dict] = {}           # 세트 키 → 트랙으로 시작 결과
    extra_data: dict[str, dict] = {}         # 직업 이름 → 비교과 결과 (분석과 동시에 오므로 먼저 끝나면 여기 두었다가 파일에 붙임)

    def write(name: str, data: dict) -> str:
        out = DEFAULT_RESULT_DIR / f"{_file_name(name)}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        with lock:
            out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(out)

    # ---------------- 직업으로 시작 ----------------
    def analyze_job(body: dict) -> dict:
        job = service.find_job(body.get("job", ""))
        start = time.perf_counter()
        report = service.analyze_job(job)
        data = {**_job_result(repo, job, report, courses), "analysis_sec": round(time.perf_counter() - start, 1),
                "combo_roadmaps": {}, "mode": mode}
        if job.name in extra_data:
            data["extracurricular"] = extra_data[job.name]
        for c in report.combos:                           # 전에 만들어 둔 세트 로드맵이 있으면 같이
            saved = service.saved_set_roadmap(job, c.key)
            if saved:
                data["combo_roadmaps"][c.key] = asdict(saved)
        job_data[job.name] = data
        data["file"] = write(job.name, data)
        return data

    def combo_roadmap(body: dict) -> dict:
        job, key = service.find_job(body.get("job", "")), body.get("key", "")
        cached = service.saved_set_roadmap(job, key) is not None
        t = time.perf_counter()
        _, roadmap = service.get_set_roadmap(job, key)
        result = {**asdict(roadmap), "cached": cached, "sec": round(time.perf_counter() - t, 2)}
        if job.name in job_data:
            job_data[job.name]["combo_roadmaps"][key] = asdict(roadmap)
            write(job.name, job_data[job.name])
        return result

    # ---------------- 트랙으로 시작 ----------------
    def recommend_jobs(body: dict) -> dict:
        t = time.perf_counter()
        report = service.recommend_jobs(list(body.get("codes") or []))
        key = combo_key(report.track_codes)
        data = {"tracks": report.track_names, "codes": report.track_codes, "cached": report.cached,
                "timings": report.timings, "sec": round(time.perf_counter() - t, 2), "mode": mode,
                "jobs": [asdict(m) for m in report.matches], "roadmaps": set_data.get(key, {}).get("roadmaps", {})}
        set_data[key] = data
        data["file"] = write("트랙_" + "+".join(report.track_names), data)
        return data

    def track_job_roadmap(body: dict) -> dict:
        codes = service.set_codes(body.get("codes") or [])
        job = service.find_job(body.get("job", ""))
        cached = service.saved_set_roadmap(job, codes) is not None
        t = time.perf_counter()
        report, roadmap = service.get_set_roadmap(job, codes)
        result = {**asdict(roadmap), "cached": cached, "sec": round(time.perf_counter() - t, 2), "job": job.name,
                  "analysis": {"cached": report.cached, "timings": report.timings, "duties": report.duties,
                               "combo_count": len(report.combos)}}
        key = combo_key(codes)
        if key in set_data:
            set_data[key]["roadmaps"][job.name] = result
            write("트랙_" + "+".join(set_data[key]["tracks"]), set_data[key])
        return result

    # ---------------- 비교과 (두 흐름이 같이 씀) ----------------
    def extracurricular(body: dict) -> dict:
        job = service.find_job(body.get("job", ""))
        if extra is None:
            return {"available": False, "job": job.name, "detail": "비교과는 --db로 켰을 때만 볼 수 있어요 (데이터가 DB에만 있음)"}
        job_cached = bool(comp_repo.job_scores(job.id))
        t0 = time.perf_counter()
        new_programs = extra.ensure_programs()
        t1 = time.perf_counter()
        scores = extra.ensure_job(job)
        t2 = time.perf_counter()
        result = extra.recommend(job)                  # 위에서 다 저장됨 → 여기서는 AI 안 부름
        t3 = time.perf_counter()
        comps = {c.code: c for c in comp_repo.list_competencies()}
        data = {
            "available": True, "job": job.name, "job_cached": job_cached, "new_programs": new_programs,
            "programs_total": len(comp_repo.list_programs()), "matched_programs": len(comp_repo.matched_program_ids()),
            "timings": {"programs": round(t1 - t0, 2) if new_programs else None,
                        "job": None if job_cached else round(t2 - t1, 2), "pick": round(t3 - t2, 2), "total": round(t3 - t0, 2)},
            "competencies": [{"code": s.code, "name": comps[s.code].name if s.code in comps else s.code,
                              "area": comps[s.code].area_name if s.code in comps else "", "score": s.score, "reason": s.reason}
                             for s in scores],
            "abilities": [{"id": a.area_code, "name": a.area_name, "score": a.score, "competency": a.competency,
                           "reason": a.reason,
                           "programs": [{"id": p.id, "title": p.title, "point": p.point, "type": p.category, "url": p.url,
                                         "score": sc, "apply_end": p.apply_end.isoformat() if p.apply_end else None}
                                        for p, sc in a.programs]} for a in result.abilities],
        }
        extra_data[job.name] = data
        if job.name in job_data:
            job_data[job.name]["extracurricular"] = data
            write(job.name, job_data[job.name])
        return data

    def options() -> dict:
        tracks = [{"code": c, "name": t.name, "kind": track_kind(t.name)} for c, t in catalog.tracks.items()
                  if catalog.is_major(c) and track_kind(t.name) in (TRACK, DEPARTMENT)]
        return {"mode": mode, "jobs": [{"code": j.id, "name": j.name} for j in repo.list_jobs()],
                "tracks": sorted(tracks, key=lambda t: (t["kind"], t["name"]))}

    routes = {"/job": analyze_job, "/combo": combo_roadmap, "/tracks": recommend_jobs, "/track_job": track_job_roadmap,
              "/extra": extracurricular}

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/options":
                self._json(200, options())
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            handler = routes.get(self.path)
            if handler is None:
                return self._send(404, b"not found", "text/plain")
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            try:
                self._json(200, handler(body))
            except (KeyError, TrackSelectionError) as e:
                self._json(404 if isinstance(e, KeyError) else 400, {"detail": str(e).strip("'")})
            except JobAnalysisFailed as e:
                self._json(409, {"detail": str(e)})

        def log_message(self, fmt, *a):
            pass

    url = f"http://localhost:{args.port}"
    print(f"[테스트 페이지] {url}  ({'실제 DB' if args.db else '그래프 + 메모리'}, 끝내려면 Ctrl+C)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
    except KeyboardInterrupt:
        pass


def _reset(repo, job_id: str, db: bool) -> None:
    """저장한 트랙 세트·세트 로드맵 지우기 (DB면 직업 선택 쪽 job_track_matches + 기본·세트 로드맵 + 직업공통능력 → 다음 실행 때 다시 분석)"""
    if not db:
        path = TEST_STORE_DIR / f"{job_id}.json"
        if path.exists():
            path.unlink()
        return
    from sqlalchemy import text
    with repo._engine.begin() as conn:
        job = conn.execute(text("SELECT id FROM jobs WHERE code = :c"), {"c": job_id}).first()
        if job:
            conn.execute(text("DELETE FROM job_track_matches WHERE job_id = :j AND track_rank IS NULL"), {"j": job.id})
            conn.execute(text("UPDATE job_track_matches SET job_rank = NULL, track_score = NULL, track_reason = NULL "
                              "WHERE job_id = :j"), {"j": job.id})
            conn.execute(text("DELETE FROM roadmaps WHERE job_id = :j AND user_id IS NULL"), {"j": job.id})
            conn.execute(text("DELETE FROM job_ncs_competencies WHERE job_id = :j"), {"j": job.id})
    print(f"[초기화] {job_id}: job_track_matches(직업 선택 쪽), 기본·세트 로드맵, 직업공통능력(job_ncs_competencies) 지움")


if __name__ == "__main__":
    main()
