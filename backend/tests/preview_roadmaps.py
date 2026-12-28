"""7단계(빈 학기 채우기) 없는 로드맵을 HTML로 미리보기 (DB 저장 없음)

실행 (backend 폴더)
    python -m tests.preview_roadmaps           # HTML 파일만 만들기 (AI 호출 없음)
    python -m tests.preview_roadmaps --serve   # http://localhost:8765 에서 '7단계 분석' 버튼 사용 (누를 때만 AI 비용)
결과: output/duty_extra/roadmap_preview.html
"""
import argparse
import json
import logging
from functools import cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.batch.combo_roadmap import ComboRoadmapBuilder, _FillReport
from app.batch.semester_filler import LOW_CREDITS, MAX_CREDITS, SemesterFiller
from app.batch.track_combos import TrackComboFinder
from app.crag.config import CRAGConfig
from app.crag.llm import OpenAILLM
from app.crag.web_search import DuckDuckGoRetriever
from app.repositories.graph_repository import get_graph
from app.repositories.roadmap_repository import create_roadmap_repository
from app.repositories.track_catalog import load_track_catalog
from app.roadmap.factory import default_combo_store
from app.batch.sync_combos import computed_combos, merge

OUT_PATH = Path(__file__).resolve().parents[1] / "output" / "duty_extra" / "roadmap_preview.html"
PORT = 8765

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>로드맵 미리보기 (7단계 제외)</title>
<style>
body{font-family:'Malgun Gothic',sans-serif;margin:20px;color:#222}
.cards{display:flex;gap:10px;flex-wrap:wrap}.card{border:1px solid #ddd;border-radius:8px;padding:8px 14px}.card b{font-size:20px;display:block}
.bar{margin:14px 0;display:flex;gap:8px;flex-wrap:wrap}select,input,button{padding:6px;font:inherit}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid #eee;padding:5px 8px;text-align:left}
tbody tr{cursor:pointer}tbody tr:hover,tr.on{background:#eef4ff}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:12px 0}.sem{border:1px solid #ddd;border-radius:8px;padding:8px;font-size:13px}
.sem h4{margin:0 0 6px}.low{background:#fff6e0}.over{background:#ffe8e8}.job{color:#1453c4;font-weight:bold}
.added{background:#d9f5d9;font-weight:bold}button.run{background:#1453c4;color:#fff;border:0;border-radius:6px;cursor:pointer;margin:6px 0}
.wrap{max-height:40vh;overflow:auto;border:1px solid #ddd;border-radius:8px}
</style></head><body>
<h2>로드맵 미리보기 (7단계 제외)</h2>
<div class="cards" id="cards"></div>
<div class="bar">
<select id="job"></select><select id="set"></select>
<select id="kind"><option value="">전체</option><option value="low">빈 학기 있음</option><option value="over">학점 초과 있음</option><option value="ok">둘 다 없음</option></select>
<select id="sort"><option value="">기본 순서</option><option value="total">총 학점 적은 순</option><option value="low">빈 학기 많은 순</option><option value="max">최대 학점 큰 순</option></select>
</div>
<div id="detail"></div>
<p id="count"></p>
<div class="wrap"><table><thead><tr><th>직업</th><th>트랙</th><th>총 학점</th><th>직업 과목</th><th>빈 학기</th><th>최대 학기 학점</th></tr></thead><tbody id="rows"></tbody></table></div>
<script>
const D = __DATA__;
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const credit = code => (D.courses[code] || [code, 0])[1];
D.items.forEach(r => {
  r.load = r.sems.map(s => s.reduce((a, c) => a + credit(c), 0));
  r.total = r.load.reduce((a, b) => a + b, 0);
  r.low = r.load.filter(v => v < D.low).length;
  r.max = Math.max(...r.load);
  r.jobCount = r.sems.flat().filter(c => D.jobCourses[r.job].includes(c)).length;
});
const n = D.items.length || 1;
const card = (t, v) => `<div class="card">${t}<b>${v}</b></div>`;
$('cards').innerHTML = card('로드맵', D.items.length)
  + card('평균 총 학점', (D.items.reduce((a, r) => a + r.total, 0) / n).toFixed(1))
  + card(`빈 학기(${D.low}학점 미만) 있음`, D.items.filter(r => r.low).length)
  + card('평균 빈 학기 수', (D.items.reduce((a, r) => a + r.low, 0) / n).toFixed(1))
  + card(`${D.maxCredits}학점 초과 학기 있음`, D.items.filter(r => r.max > D.maxCredits).length)
  + card('직업 과목 평균', (D.items.reduce((a, r) => a + r.jobCount, 0) / n).toFixed(1));
const options = (id, all, values) => $(id).innerHTML = `<option value="">${all}</option>` + [...new Set(values)].sort().map(v => `<option>${esc(v)}</option>`).join('');
options('job', '직업 전체', D.items.map(r => r.job));
// 트랙 목록은 고른 직업에 있는 것만 (앱에서도 직업에 없는 트랙은 고를 수 없음)
const setOptions = () => options('set', '트랙 전체', D.items.filter(r => !$('job').value || r.job === $('job').value).map(r => r.set));
setOptions();
let shown = [];
function show(r, tr) {
  document.querySelectorAll('tr.on').forEach(e => e.classList.remove('on'));
  if (tr) tr.classList.add('on');
  $('detail').innerHTML = `<h3>${esc(r.job)} · ${esc(r.set)} (총 ${r.total}학점)</h3>` + grid(r, r.sems, [])
    + `<small>파란 글씨: 직업 관련 과목 · 노란 칸: ${D.low}학점 미만 · 빨간 칸: ${D.maxCredits}학점 초과 · 초록: 7단계에서 추가</small>`
    + `<div><button class="run" id="run">7단계 분석</button></div><div id="after"></div>`;
  $('run').onclick = () => fill(r);
}
function grid(r, sems, added) {
  return '<div class="grid">' + sems.map((s, i) => {
    const load = s.reduce((a, c) => a + credit(c), 0);
    return `<div class="sem ${load < D.low ? 'low' : ''} ${load > D.maxCredits ? 'over' : ''}"><h4>${Math.floor(i / 2) + 1}-${i % 2 + 1} (${load}학점)</h4>`
      + s.map(c => `<div class="${added.includes(c) ? 'added' : D.jobCourses[r.job].includes(c) ? 'job' : ''}">${esc((D.courses[c] || [c])[0])} (${credit(c)})</div>`).join('') + '</div>';
  }).join('') + '</div>';
}
async function fill(r) {
  const box = $('after');
  if (location.protocol === 'file:') { box.textContent = '이 버튼은 python -m tests.preview_roadmaps --serve 로 열어야 동작해요.'; return; }
  $('run').disabled = true;
  box.textContent = '7단계 분석 중... (웹 검색 + AI)';
  try {
    const res = await fetch('/fill', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: r.id }) });
    const d = await res.json();
    if (d.error) throw new Error(d.error);
    Object.assign(D.courses, d.courses);
    const total = d.sems.flat().reduce((a, c) => a + credit(c), 0);
    const added = d.added.map(x => x.code);
    box.innerHTML = `<h3>7단계 후 (총 ${r.total} → ${total}학점, 추가 ${added.length}과목)</h3>`
      + (d.gaps ? grid(r, d.sems, added) : `<p>${D.low}학점 미만 학기가 없어서 7단계를 거쳐도 그대로예요.</p>`)
      + '<ul>' + d.added.map(x => `<li>${esc(x.semester)} · ${esc((D.courses[x.code] || [x.code])[0])} — ${esc(x.reason)} (${x.how === 'llm' ? 'AI 선택' : '이름 유사'})</li>`).join('') + '</ul>';
  } catch (e) {
    box.textContent = '실패: ' + e.message;
  }
  if ($('run')) $('run').disabled = false;
}
function draw() {
  const job = $('job').value, set = $('set').value, kind = $('kind').value, sort = $('sort').value;
  shown = D.items.filter(r => (!job || r.job === job) && (!set || r.set === set)
    && (!kind || (kind === 'low' && r.low) || (kind === 'over' && r.max > D.maxCredits) || (kind === 'ok' && !r.low && r.max <= D.maxCredits)));
  if (sort) shown.sort((a, b) => sort === 'total' ? a.total - b.total : b[sort] - a[sort]);
  $('count').textContent = `${shown.length}개 (줄을 누르면 위에 학기별 표가 나와요)`;
  $('rows').innerHTML = shown.map((r, i) => `<tr data-i="${i}"><td>${esc(r.job)}</td><td>${esc(r.set)}</td><td>${r.total}</td><td>${r.jobCount}</td><td>${r.low}</td><td>${r.max}</td></tr>`).join('');
  if (shown.length) show(shown[0], $('rows').firstElementChild); else $('detail').innerHTML = '';
}
['set', 'kind', 'sort'].forEach(id => $(id).onchange = draw);
$('job').onchange = () => { setOptions(); $('set').value = ''; draw(); };
$('rows').onclick = e => { const tr = e.target.closest('tr'); if (tr) show(shown[tr.dataset.i], tr); };
draw();
</script></body></html>
"""


def render(data: dict) -> str:
    return PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def collect(repo, finder, store, builder, catalog, context: list | None = None) -> dict:
    """계산한 트랙 세트마다 1~6단계 로드맵"""
    data = {"low": LOW_CREDITS, "maxCredits": MAX_CREDITS, "courses": {}, "jobCourses": {}, "items": []}
    jobs = repo.list_jobs()
    for i, job in enumerate(jobs, 1):
        print(f"({i}/{len(jobs)}) {job.name}")
        courses = {c.course_id: c.weight for c in repo.list_roadmap_courses(job.id)}
        # check_combos처럼 새로 계산 + 저장에만 있는 세트 (DB에는 아무것도 저장 안 함)
        combos = merge(computed_combos(repo, finder, job.id), store.list_combos(job.id))
        data["jobCourses"][job.name] = list(courses)
        for combo in combos:
            tracks = [catalog.tracks[c] for c in combo.track_codes if catalog.is_major(c)]
            if len(tracks) != len(combo.track_codes):
                continue                                   # 제외한 트랙이 든 세트
            roadmap = builder._build(job, combo.key, tracks)
            placements = roadmap.placements
            if context is not None:
                context.append((job, placements, roadmap.reasons))
            sems = [sorted(c for c, no in placements.items() if no == s) for s in range(1, 9)]
            for code in placements:
                course = catalog.courses.get(code)
                data["courses"][code] = [course.name, course.credit or 0] if course else [code, 0]
            data["items"].append({"id": len(data["items"]), "job": job.name,
                                  "set": " + ".join(t.name for t in tracks), "sems": sems})
    return data


def run_step7(filler, repo, catalog, job, placements: dict, reasons: dict) -> dict:
    """1~6단계 결과의 복사본에 7단계만 실행 (저장 안 함)"""
    report = _FillReport(duties=[d.name for d in repo.list_job_duties(job.id)],
                         placements=dict(placements), reasons=dict(reasons))
    gaps = len(filler.gaps(job, report))
    filler.fill_report(job, report)
    added = [{"semester": f["semester"], "code": p["code"], "reason": p["reason"], "how": p["how"]}
             for f in report.fills for p in f["picks"]]
    courses = {}
    for item in added:
        course = catalog.courses[item["code"]]
        courses[item["code"]] = [course.name, course.credit or 0]
    sems = [sorted(c for c, no in report.placements.items() if no == s) for s in range(1, 9)]
    return {"gaps": gaps, "sems": sems, "added": added, "courses": courses}


def serve(page: str, fill) -> None:
    """내 컴퓨터에서만 열리는 미리보기 서버 (/fill 결과는 같은 조합이면 다시 호출하지 않음)"""
    done: dict[int, dict] = {}

    class Handler(BaseHTTPRequestHandler):
        def _send(self, body: str, kind: str) -> None:
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._send(page, "text/html")

        def do_POST(self):
            # JSON 요청만 받음 (다른 사이트에서 몰래 호출해 AI 비용이 나가지 않게)
            if self.path != "/fill" or self.headers.get("Content-Type") != "application/json":
                self.send_error(404)
                return
            try:
                no = int(json.loads(self.rfile.read(int(self.headers["Content-Length"])))["id"])
                if no not in done:
                    done[no] = fill(no)
                result = done[no]
            except Exception as e:
                logging.exception("7단계 실패")
                result = {"error": f"{type(e).__name__}: {e}"}
            self._send(json.dumps(result, ensure_ascii=False), "application/json")

        def log_message(self, *args):
            pass

    print(f"http://localhost:{PORT} 에서 여세요 (끄기: Ctrl+C)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true", help="7단계 분석 버튼을 쓸 수 있는 미리보기 서버")
    args = parser.parse_args()
    repo, graph, catalog = create_roadmap_repository(), get_graph(), load_track_catalog()
    repo.list_jobs = cache(repo.list_jobs)
    repo.list_job_duties = cache(repo.list_job_duties)
    repo.list_roadmap_courses = cache(repo.list_roadmap_courses)
    builder = ComboRoadmapBuilder(repo, catalog, store=None)      # filler 없음 = 7단계 제외
    context: list = []
    data = collect(repo, TrackComboFinder(catalog, graph), default_combo_store(repo, catalog), builder, catalog, context)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(render(data), encoding="utf-8")
    print(f"\n로드맵 {len(data['items'])}개 → {OUT_PATH}")
    if args.serve:
        config = CRAGConfig()
        filler = SemesterFiller(catalog, llm=OpenAILLM(model=config.llm_model),
                                web=DuckDuckGoRetriever(max_results=config.web_max_results), model=config.llm_model)
        serve(render(data), lambda no: run_step7(filler, repo, catalog, *context[no]))


if __name__ == "__main__":
    main()
