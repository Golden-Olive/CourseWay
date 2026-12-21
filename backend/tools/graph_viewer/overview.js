/*
overview.js — 개요 뷰어. Canvas 2D로 그린다(노드 약 1만, 엣지 약 2만이라 SVG는 느림).
레이아웃은 열 고정: 학부 | 트랙 | 과목 ‖ (통합 영역) ‖ 능력단위(격자) | 세분류 | 직업
같은 열 안에서는 코드 순으로 정렬해, 세분류·능력단위·직업이 서로 같은 높이에 오게 한다.
능력단위요소(element)는 능력단위를 클릭했을 때만 펼친다.
*/
(async function () {
  const { TYPES, EDGE_STYLES, SCORE_STYLE, REGION_BG, shapePath, esc } = GV;
  const cv = document.getElementById("cv");
  const ctx = cv.getContext("2d");
  const statusEl = document.getElementById("status");
  const tip = document.getElementById("tooltip");

  let G;
  try {
    G = await GV.loadGraph();
  } catch (err) {
    statusEl.textContent = err.message;
    return;
  }

  // ---------- 레이아웃 ----------
  const H = 3000;
  // 열(밴드): x0, 폭, 열 수. 수가 많은 열은 격자로 놓아 화면 비율을 맞춘다.
  const BANDS = {
    department: { x0: -400, w: 0,  cols: 1 },
    track:   { x0: 0,    w: 0,    cols: 1 },
    course:  { x0: 450,  w: 150,  cols: 3 },
    unit:    { x0: 1600, w: 1200, cols: 40 },
    segment: { x0: 2950, w: 150,  cols: 4 },
    job:     { x0: 3300, w: 250,  cols: 6 },
  };
  const REGIONS = [
    { key: "hansung", x0: -550, x1: 700,  title: "한성대 교과목 그래프" },
    { key: "bridge",  x0: 700,  x1: 1550, title: "통합 엣지" },
    { key: "ncs",     x0: 1550, x1: 3700, title: "NCS 그래프" },
  ];
  const COL_TITLES = [["학부", -400], ["트랙", 0], ["과목", 450], ["능력단위", 1600], ["세분류", 2950], ["직업", 3300]];

  const byType = {};
  for (const n of G.nodes) (byType[n.t] ||= []).push(n);

  const CAT_ORDER = { "전공/기타": 0, "교양": 1, "외부/학점인정": 2 };
  byType.track.sort((a, b) => (CAT_ORDER[a.category] ?? 9) - (CAT_ORDER[b.category] ?? 9) || a.label.localeCompare(b.label, "ko"));
  const trackRank = new Map(byType.track.map((n, i) => [n.id, i]));
  const courseRank = (n) => Math.min(9999, ...G.adj.get(n.id).filter((a) => a.edge.type === "course_track").map((a) => trackRank.get(a.other)));
  // 학부는 연결된 트랙 순서대로 놓아 선이 덜 엇갈리게 한다
  const deptRank = (n) => Math.min(9999, ...G.adj.get(n.id).filter((a) => a.edge.type === "dept_track").map((a) => trackRank.get(a.other)));
  byType.department?.sort((a, b) => deptRank(a) - deptRank(b));
  byType.course.forEach((n) => (n._rank = courseRank(n)));
  byType.course.sort((a, b) => a._rank - b._rank || a.label.localeCompare(b.label, "ko"));
  byType.segment.sort((a, b) => a.code.localeCompare(b.code));
  byType.unit.sort((a, b) => a.code.localeCompare(b.code));
  const jobKey = (n) => {
    const segs = G.adj.get(n.id).filter((a) => a.edge.type === "job_segment").map((a) => a.other.slice(8));
    const units = G.adj.get(n.id).filter((a) => a.edge.type === "job_unit").map((a) => a.other.slice(5));
    return [...segs, ...units].sort()[0] || "z";
  };
  byType.job.forEach((n) => (n._key = jobKey(n)));
  byType.job.sort((a, b) => a._key.localeCompare(b._key) || a.code.localeCompare(b.code));

  const spacing = {};
  for (const [t, b] of Object.entries(BANDS)) {
    const list = byType[t] || [];
    const rows = Math.ceil(list.length / b.cols);
    const dy = H / Math.max(rows - 1, 1);
    const dx = b.cols > 1 ? b.w / (b.cols - 1) : 0;
    spacing[t] = { dx, dy };
    list.forEach((n, i) => {
      n.x = b.x0 + (i % b.cols) * dx;
      n.y = Math.floor(i / b.cols) * dy;
    });
  }

  // 통합 엣지가 닿는 NCS 노드(흐리게 표시 옵션용)
  const bridged = new Set();
  for (const e of G.edges) if (e.type === "course_unit") { bridged.add(e.s); bridged.add(e.d); }
  for (const n of byType.unit) if (bridged.has(n.id)) for (const a of G.adj.get(n.id)) if (a.edge.type !== "course_unit") bridged.add(a.other);

  // ---------- 상태 ----------
  const state = {
    edges: new Set([...document.querySelectorAll("[data-edge]")].filter((c) => c.checked).map((c) => c.dataset.edge)),
    minWeight: 0, minScore: 2, showRejected: false, dimUnbridged: true,
    selected: null, hover: null, expanded: new Set(),
  };
  const view = { k: 1, x: 0, y: 0 };   // 화면 = 월드 * k + (x, y)
  let elementNodes = new Map();         // 펼친 요소 노드 id -> 노드

  function rebuildElements() {
    elementNodes = new Map();
    for (const uid of state.expanded) {
      const u = G.byId.get(uid);
      const els = G.elements[u.code] || [];
      els.forEach(([key, name], i) => {
        const id = "element:" + key;
        elementNodes.set(id, { id, t: "element", label: name, code: key, unit: uid, u, off: i + 1 });
      });
    }
  }
  const nodeById = (id) => G.byId.get(id) || elementNodes.get(id);

  function bridgeVisible(b) {
    return b.rejected ? state.showRejected : b.score >= state.minScore;
  }
  function edgeVisible(e) {
    if (!state.edges.has(e.type)) return false;
    if (e.type === "course_unit" && e.weight < state.minWeight) return false;
    return true;
  }
  // 펼친 요소에 붙는 엣지(능력단위-요소, 과목-요소)
  function elementEdges() {
    const out = [];
    for (const el of elementNodes.values()) {
      out.push({ s: el.unit, d: el.id, type: "unit_element" });
      for (const b of G.bridgeByUnit.get(el.unit.slice(5)) || []) {
        if (b.el === el.code && bridgeVisible(b)) out.push({ s: "course:" + b.course, d: el.id, type: "course_element", b });
      }
    }
    return out;
  }

  // 선택된 노드의 이웃(강조용)
  let focus = null;
  function computeFocus() {
    if (!state.selected) { focus = null; return; }
    const id = state.selected;
    focus = new Set([id]);
    for (const a of G.adj.get(id) || []) if (edgeVisible(a.edge)) focus.add(a.other);
    for (const e of elementEdges()) if (e.s === id || e.d === id) { focus.add(e.s); focus.add(e.d); }
    const n = nodeById(id);
    if (n && n.t === "element") focus.add(n.unit);
  }

  // ---------- 그리기 ----------
  let dpr = 1, W = 0, Hs = 0, dirty = true;
  function resize() {
    dpr = window.devicePixelRatio || 1;
    const r = cv.getBoundingClientRect();
    W = r.width; Hs = r.height;
    cv.width = W * dpr; cv.height = Hs * dpr;
    dirty = true;
  }
  function fit() {
    const x0 = -550, x1 = 3700, y0 = -200, y1 = H + 50;
    view.k = Math.min(W / (x1 - x0), Hs / (y1 - y0));
    view.x = (W - (x1 - x0) * view.k) / 2 - x0 * view.k;
    view.y = (Hs - (y1 - y0) * view.k) / 2 - y0 * view.k;
    dirty = true;
  }
  const sx = (x) => x * view.k + view.x, sy = (y) => y * view.k + view.y;
  const nodeR = (t) => TYPES[t].size * Math.max(0.6, Math.min(3, Math.sqrt(view.k * 6)));

  function drawEdges(list, alphaOf) {
    // 같은 모양끼리 묶어 한 번에 그린다
    const groups = new Map();
    for (const e of list) {
      const a = nodeById(e.s), b = nodeById(e.d);
      if (!a || !b) continue;
      let color, width, dash = [], alpha;
      if (e.type === "course_unit") {
        color = EDGE_STYLES.course_unit.color; width = 0.5 + e.weight * 3; alpha = focus ? 0.4 + e.coverage * 0.6 : 0.12 + e.coverage * 0.5;
      } else if (e.type === "course_element") {
        const st = e.b.rejected ? SCORE_STYLE.rejected : SCORE_STYLE[e.b.score];
        color = st.color; dash = st.dash; width = 1.6; alpha = 0.9;
      } else {
        color = EDGE_STYLES[e.type].color; width = 0.6; alpha = 0.35;
      }
      alpha *= alphaOf(e);
      if (alpha <= 0.01) continue;
      const key = `${color}|${width.toFixed(1)}|${dash.join(",")}|${alpha.toFixed(2)}`;
      if (!groups.has(key)) groups.set(key, { color, width, dash, alpha, segs: [] });
      groups.get(key).segs.push(a, b);
    }
    for (const g of groups.values()) {
      ctx.beginPath();
      for (let i = 0; i < g.segs.length; i += 2) {
        ctx.moveTo(sx(g.segs[i].x), sy(g.segs[i].y));
        ctx.lineTo(sx(g.segs[i + 1].x), sy(g.segs[i + 1].y));
      }
      ctx.strokeStyle = g.color; ctx.lineWidth = g.width; ctx.globalAlpha = g.alpha; ctx.setLineDash(g.dash);
      ctx.stroke();
    }
    ctx.setLineDash([]); ctx.globalAlpha = 1;
  }

  function nodeAlpha(n) {
    if (focus) return focus.has(n.id) ? 1 : 0.12;
    if (state.dimUnbridged && TYPES[n.t].graph === "ncs" && n.t !== "element" && !bridged.has(n.id)) return 0.25;
    return 1;
  }

  function drawNodes(list) {
    const groups = new Map();
    for (const n of list) {
      const x = sx(n.x), y = sy(n.y);
      if (x < -20 || x > W + 20 || y < -20 || y > Hs + 20) continue;
      const a = nodeAlpha(n);
      const key = n.t + "|" + a;
      if (!groups.has(key)) groups.set(key, { t: n.t, a, pts: [] });
      groups.get(key).pts.push(x, y);
    }
    for (const g of groups.values()) {
      const T = TYPES[g.t], r = nodeR(g.t);
      ctx.beginPath();
      for (let i = 0; i < g.pts.length; i += 2) shapePath(ctx, T.shape, g.pts[i], g.pts[i + 1], r);
      ctx.globalAlpha = g.a; ctx.fillStyle = T.color; ctx.fill();
      if (r > 3) { ctx.strokeStyle = "#fff"; ctx.lineWidth = 0.8; ctx.stroke(); }
    }
    ctx.globalAlpha = 1;
  }

  function drawLabel(n, bold) {
    const r = nodeR(n.t);
    const text = n.label.length > 22 ? n.label.slice(0, 22) + "…" : n.label;
    ctx.font = `${bold ? "700 " : ""}11px "Malgun Gothic", sans-serif`;
    ctx.lineWidth = 3; ctx.strokeStyle = "rgba(255,255,255,.9)"; ctx.fillStyle = "#111827";
    ctx.strokeText(text, sx(n.x) + r + 3, sy(n.y) + 4);
    ctx.fillText(text, sx(n.x) + r + 3, sy(n.y) + 4);
  }

  // 펼친 요소는 확대 배율과 상관없이 능력단위 오른쪽 아래로 일정 간격(가로 24px, 세로 16px)으로 늘어놓는다
  function placeElements() {
    for (const n of elementNodes.values()) {
      n.x = n.u.x + 24 / view.k;
      n.y = n.u.y + n.off * 16 / view.k;
    }
  }

  function draw() {
    placeElements();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#f3f4f6"; ctx.fillRect(0, 0, W, Hs);
    // 영역 배경과 제목
    for (const R of REGIONS) {
      ctx.fillStyle = REGION_BG[R.key];
      ctx.fillRect(sx(R.x0), sy(-200), (R.x1 - R.x0) * view.k, (H + 300) * view.k);
      ctx.fillStyle = "#6b7280"; ctx.font = "700 14px 'Malgun Gothic', sans-serif";
      ctx.fillText(R.title, sx(R.x0) + 8, Math.max(sy(-200) + 20, 18));
    }
    ctx.font = "12px 'Malgun Gothic', sans-serif"; ctx.fillStyle = "#9ca3af";
    for (const [t, x] of COL_TITLES) ctx.fillText(t, sx(x) - 8, Math.max(sy(-200) + 40, 36));

    const elEdges = elementEdges();
    // 선택이 있으면 선택 노드에 닿는 엣지(선택한 능력단위의 펼친 요소 엣지 포함)만 진하게
    const sel = state.selected, selNode = sel && nodeById(sel);
    const ea = (e) => {
      if (!focus) return 1;
      if (e.s === sel || e.d === sel) return 1;
      const d = elementNodes.get(e.d);
      if (d && (d.unit === sel || (selNode?.t === "element" && e.d === sel))) return 1;
      return 0.06;
    };
    drawEdges(G.edges.filter((e) => edgeVisible(e) && e.type !== "course_unit"), ea);
    drawEdges(G.edges.filter((e) => edgeVisible(e) && e.type === "course_unit"), ea);  // 통합 엣지는 위에
    drawEdges(elEdges, ea);
    drawNodes(G.nodes);
    drawNodes([...elementNodes.values()]);

    // 라벨: 간격이 충분히 벌어진 열, 펼친 요소, 선택·이웃, 호버
    const shown = new Set();
    for (const [t, sp] of Object.entries(spacing)) {
      const ok = sp.dy * view.k > 12 && (BANDS[t].cols === 1 || sp.dx * view.k > 130);
      if (!ok) continue;
      for (const n of byType[t]) {
        const y = sy(n.y), x = sx(n.x);
        if (y > -10 && y < Hs + 10 && x > -50 && x < W + 10 && nodeAlpha(n) > 0.2) { drawLabel(n); shown.add(n.id); }
      }
    }
    if (elementNodes.size <= 80) for (const n of elementNodes.values()) if (!shown.has(n.id) && nodeAlpha(n) > 0.2) { drawLabel(n); shown.add(n.id); }
    if (focus && focus.size < 300) for (const id of focus) if (!shown.has(id)) drawLabel(nodeById(id), id === state.selected);
    if (state.selected && nodeById(state.selected)) {
      const n = nodeById(state.selected);
      ctx.beginPath(); shapePath(ctx, "circle", sx(n.x), sy(n.y), nodeR(n.t) + 5);
      ctx.strokeStyle = "#111827"; ctx.lineWidth = 2; ctx.stroke();
    }
    if (state.hover) drawLabel(nodeById(state.hover), true);
  }
  function loop() {
    if (dirty) { dirty = false; draw(); }
    requestAnimationFrame(loop);
  }

  // ---------- 찾기 (마우스 위치의 노드) ----------
  function pick(mx, my) {
    let best = null, bd = 9 * 9;
    const test = (n) => {
      const dx = sx(n.x) - mx, dy = sy(n.y) - my, d = dx * dx + dy * dy;
      const r = Math.max(nodeR(n.t) + 2, 5);
      if (d < Math.max(bd, 0) && d <= r * r + 30) { bd = d; best = n; }
    };
    // 펼친 요소 → 선택 이웃 → 나머지 순으로 찾는다(촘촘한 격자에서 강조된 노드를 먼저 집도록)
    for (const n of elementNodes.values()) test(n);
    if (best) return best;
    if (focus) for (const id of focus) { const n = nodeById(id); if (n) test(n); }
    if (best) return best;
    for (const n of G.nodes) test(n);
    return best;
  }

  // ---------- 상세 패널 ----------
  const detail = document.getElementById("detail");
  const tag = (t) => `<span class="tag" style="background:${TYPES[t].color}">${TYPES[t].name}</span>`;
  const link = (id, text) => `<div class="hit" data-go="${esc(id)}">${text}</div>`;
  const scoreBadge = (b) => `<span class="score s${b.score}">${b.score}</span>`;

  function bridgeList(list, labelOf) {
    const vis = list.filter(bridgeVisible).sort((a, b) => b.score - a.score || b.sim - a.sim);
    if (!vis.length) return `<div class="meta">없음</div>`;
    return vis.map((b) => link(labelOf.id(b), `${scoreBadge(b)}${esc(labelOf.text(b))} <span class="meta">sim ${b.sim.toFixed(3)}</span>`)
      + (b.ev ? `<div class="ev">${esc(b.ev)}</div>` : "")).join("");
  }

  function renderDetail(id) {
    const n = nodeById(id);
    if (!n) { detail.innerHTML = ""; return; }
    const adj = G.adj.get(id) || [];
    const nb = (type) => adj.filter((a) => a.edge.type === type);
    let h = `${tag(n.t)}<div class="dtitle">${esc(n.label)}</div><div class="meta">${esc(n.code || id.split(":")[1])}</div>`;
    if (n.t === "course" || n.t === "job") h += `<div style="margin:6px 0"><a class="btn" href="ego.html?id=${encodeURIComponent(id)}" target="_blank">상세 그래프 열기 ↗</a></div>`;

    if (n.t === "course") {
      h += `<div class="meta">${n.credit ?? "?"}학점 · ${esc(n.overview)}</div>`;
      h += `<div class="dsub">트랙</div>` + nb("course_track").map((a) => link(a.other, `${esc(G.byId.get(a.other).label)} <span class="meta">${a.edge.isu} · ${a.edge.sem}</span>`)).join("");
      const cu = nb("course_unit").sort((a, b) => b.edge.weight - a.edge.weight);
      h += `<div class="dsub">통합 능력단위 ${cu.length}</div>` + (cu.map((a) => link(a.other, `${esc(G.byId.get(a.other).label)} <span class="meta">w ${a.edge.weight} · ${a.edge.n_high}/${a.edge.n_el} 요소 · 최고 ${a.edge.max}점</span>`)).join("") || `<div class="meta">없음</div>`);
      h += `<div class="dsub">통합 요소 (점수·근거)</div>` + bridgeList(G.bridgeByCourse.get(n.code) || [], {
        id: (b) => "element:" + b.el, text: (b) => `${G.elName.get(b.el)?.name ?? b.el} (${G.byId.get("unit:" + b.el.split("#")[0])?.label ?? ""})` });
    } else if (n.t === "unit") {
      const seg = nb("segment_unit")[0];
      h += `<div class="meta">수준 ${n.level}${seg ? " · " + esc(G.byId.get(seg.other).path) : ""}</div>`;
      if (seg) h += link(seg.other, `세분류: ${esc(G.byId.get(seg.other).label)}`);
      const cu = nb("course_unit").sort((a, b) => b.edge.weight - a.edge.weight);
      h += `<div class="dsub">연결된 과목 ${cu.length}</div>` + (cu.map((a) => link(a.other, `${esc(G.byId.get(a.other).label)} <span class="meta">w ${a.edge.weight}</span>`)).join("") || `<div class="meta">없음</div>`);
      h += `<div class="dsub">과목-요소 판정</div>` + bridgeList(G.bridgeByUnit.get(n.code) || [], {
        id: (b) => "course:" + b.course, text: (b) => `${G.byId.get("course:" + b.course)?.label ?? b.course} → ${G.elName.get(b.el)?.name ?? b.el}` });
      const jobs = nb("job_unit");
      h += `<div class="dsub">직업 ${jobs.length}</div>` + jobs.slice(0, 40).map((a) => link(a.other, esc(G.byId.get(a.other).label))).join("");
      h += `<div class="dsub">요소 ${(G.elements[n.code] || []).length}</div>` + (G.elements[n.code] || []).map(([k, nm]) => link("element:" + k, esc(nm))).join("");
    } else if (n.t === "element") {
      const u = G.byId.get(n.unit);
      h += link(n.unit, `능력단위: ${esc(u.label)}`);
      h += `<div class="dsub">과목 판정</div>` + bridgeList((G.bridgeByUnit.get(u.code) || []).filter((b) => b.el === n.code), {
        id: (b) => "course:" + b.course, text: (b) => G.byId.get("course:" + b.course)?.label ?? b.course });
    } else if (n.t === "segment") {
      h += `<div class="meta">${esc(n.path)}</div>`;
      const units = nb("segment_unit");
      h += `<div class="dsub">능력단위 ${units.length} (통합 ${units.filter((a) => bridged.has(a.other)).length})</div>` + units.map((a) => link(a.other, (bridged.has(a.other) ? "● " : "") + esc(G.byId.get(a.other).label))).join("");
      h += `<div class="dsub">직업</div>` + nb("job_segment").map((a) => link(a.other, esc(G.byId.get(a.other).label))).join("");
    } else if (n.t === "job") {
      h += `<div class="dsub">세분류</div>` + nb("job_segment").map((a) => link(a.other, esc(G.byId.get(a.other).label))).join("");
      const units = nb("job_unit");
      // 능력단위를 거쳐 닿는 과목(가중치 합)
      const reach = new Map();
      for (const a of units) for (const b of G.adj.get(a.other)) if (b.edge.type === "course_unit") reach.set(b.other, (reach.get(b.other) || 0) + b.edge.weight);
      const top = [...reach].sort((a, b) => b[1] - a[1]);
      h += `<div class="dsub">능력단위를 거쳐 닿는 과목 ${top.length}</div>` + (top.slice(0, 50).map(([cid, w]) => link(cid, `${esc(G.byId.get(cid).label)} <span class="meta">Σw ${w.toFixed(3)}</span>`)).join("") || `<div class="meta">없음</div>`);
      h += `<div class="dsub">능력단위 ${units.length}</div>` + units.map((a) => link(a.other, (bridged.has(a.other) ? "● " : "") + esc(G.byId.get(a.other).label) + ` <span class="meta">직책수준 ${a.edge.levels.join(",")}</span>`)).join("");
    } else if (n.t === "department") {
      const ts = nb("dept_track");
      h += `<div class="meta">${esc(n.category)}</div><div class="dsub">트랙 ${ts.length}</div>` + ts.map((a) => link(a.other, `${esc(G.byId.get(a.other).label)} <span class="meta">${esc(a.edge.note)}</span>`)).join("");
    } else if (n.t === "track") {
      const depts = nb("dept_track");
      if (depts.length) h += depts.map((a) => link(a.other, `학부: ${esc(G.byId.get(a.other).label)}`)).join("");
      const cs = nb("course_track");
      h += `<div class="meta">${esc(n.category)}</div><div class="dsub">과목 ${cs.length}</div>` + cs.map((a) => link(a.other, `${esc(G.byId.get(a.other).label)} <span class="meta">${a.edge.isu} · ${a.edge.sem}</span>`)).join("");
    }
    detail.innerHTML = h;
  }

  detail.addEventListener("click", (ev) => {
    const el = ev.target.closest("[data-go]");
    if (el) goTo(el.dataset.go);
  });

  function select(id) {
    state.selected = id;
    computeFocus();
    if (id) renderDetail(id);
    dirty = true;
  }
  function goTo(id) {
    if (id.startsWith("element:")) {
      const uid = "unit:" + id.slice(8).split("#")[0];
      if (!state.expanded.has(uid)) { state.expanded.add(uid); rebuildElements(); }
    } else if (id.startsWith("unit:") && !state.expanded.has(id)) {
      state.expanded.add(id); rebuildElements();
    }
    const n = nodeById(id);
    if (!n) return;
    select(id);
    placeElements();
    // 선택 노드와 이웃이 모두 보이게 맞춘다
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const fid of focus) {
      const f = nodeById(fid);
      if (!f) continue;
      x0 = Math.min(x0, f.x); y0 = Math.min(y0, f.y); x1 = Math.max(x1, f.x); y1 = Math.max(y1, f.y);
    }
    const pad = 80;
    view.k = Math.max(0.1, Math.min(2.5, (W - 2 * pad) / Math.max(x1 - x0, 1), (Hs - 2 * pad) / Math.max(y1 - y0, 1)));
    view.x = W / 2 - (x0 + x1) / 2 * view.k; view.y = Hs / 2 - (y0 + y1) / 2 * view.k;
    dirty = true;
  }

  // ---------- 입력 ----------
  let drag = null;
  cv.addEventListener("mousedown", (e) => { drag = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, moved: false }; });
  window.addEventListener("mouseup", (e) => {
    if (drag && !drag.moved) {
      const r = cv.getBoundingClientRect();
      const n = pick(e.clientX - r.left, e.clientY - r.top);
      if (!n) select(null);
      else {
        if (n.t === "unit") {
          if (state.expanded.has(n.id) && state.selected === n.id) state.expanded.delete(n.id);
          else state.expanded.add(n.id);
          rebuildElements();
        }
        select(n.id);
      }
    }
    drag = null;
  });
  cv.addEventListener("mousemove", (e) => {
    const r = cv.getBoundingClientRect();
    if (drag) {
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
      view.x = drag.vx + dx; view.y = drag.vy + dy; dirty = true;
      return;
    }
    const n = pick(e.clientX - r.left, e.clientY - r.top);
    const id = n ? n.id : null;
    if (id !== state.hover) { state.hover = id; dirty = true; }
    if (n) {
      tip.style.display = "block";
      tip.style.left = e.clientX + 14 + "px"; tip.style.top = e.clientY + 14 + "px";
      tip.innerHTML = `${tag(n.t)}<b>${esc(n.label)}</b><div class="meta">${esc(n.code || "")}${n.t === "unit" ? " · 클릭: 요소 펼치기/접기" : ""}</div>`;
    } else tip.style.display = "none";
  });
  cv.addEventListener("mouseleave", () => { tip.style.display = "none"; });
  cv.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = cv.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    const f = Math.exp(-e.deltaY * 0.0015), k = Math.max(0.05, Math.min(20, view.k * f));
    view.x = mx - (mx - view.x) * (k / view.k); view.y = my - (my - view.y) * (k / view.k); view.k = k;
    dirty = true;
  }, { passive: false });
  window.addEventListener("resize", () => { resize(); });

  document.querySelectorAll("[data-edge]").forEach((c) => c.addEventListener("change", () => {
    c.checked ? state.edges.add(c.dataset.edge) : state.edges.delete(c.dataset.edge);
    computeFocus(); dirty = true;
  }));
  const mw = document.getElementById("minWeight");
  mw.addEventListener("input", () => { state.minWeight = +mw.value; document.getElementById("minWeightV").textContent = mw.value; computeFocus(); dirty = true; });
  const refreshDetail = () => { computeFocus(); if (state.selected) renderDetail(state.selected); dirty = true; };
  document.getElementById("minScore").addEventListener("change", (e) => { state.minScore = +e.target.value; refreshDetail(); });
  document.getElementById("showRejected").addEventListener("change", (e) => { state.showRejected = e.target.checked; refreshDetail(); });
  document.getElementById("dimUnbridged").addEventListener("change", (e) => { state.dimUnbridged = e.target.checked; dirty = true; });

  const results = document.getElementById("results");
  document.getElementById("search").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    if (!q) { results.innerHTML = ""; return; }
    const hits = G.nodes.filter((n) => n.label.toLowerCase().includes(q) || (n.code || "").toLowerCase().includes(q)).slice(0, 15);
    results.innerHTML = hits.map((n) => `<div class="hit" data-go="${esc(n.id)}">${tag(n.t)}${esc(n.label)} <span class="meta">${esc(n.code || "")}</span></div>`).join("") || `<div class="meta">결과 없음</div>`;
  });
  results.addEventListener("click", (ev) => { const el = ev.target.closest("[data-go]"); if (el) goTo(el.dataset.go); });

  // ---------- 범례·메타 ----------
  const legend = document.getElementById("legend");
  const shapeIcon = (t) => `<svg width="14" height="14" viewBox="-7 -7 14 14"><path d="${GV.shapeSvg(TYPES[t].shape, 5)}" fill="${TYPES[t].color}"/></svg>`;
  legend.innerHTML = Object.keys(TYPES).map((t) => `<span>${shapeIcon(t)}${TYPES[t].name}</span>`).join("")
    + `<span><i class="swatch" style="border-color:${EDGE_STYLES.course_track.color}"></i>한성대 내부</span>`
    + `<span><i class="swatch" style="border-color:${EDGE_STYLES.segment_unit.color}"></i>NCS 내부</span>`
    + `<span><i class="swatch" style="border-color:${EDGE_STYLES.course_unit.color}"></i>통합 (굵기=weight)</span>`
    + `<span><i class="swatch" style="border-color:${SCORE_STYLE[3].color}"></i>요소 3점</span>`
    + `<span><i class="swatch" style="border-color:${SCORE_STYLE[2].color};border-top-style:dashed"></i>요소 2점</span>`
    + `<span><i class="swatch" style="border-color:${SCORE_STYLE.rejected.color};border-top-style:dotted"></i>탈락 0~1점</span>`;
  const m = G.meta;
  document.getElementById("meta").innerHTML = `생성 ${esc(m.generated_at)} · 판정된 과목 ${m.judged_courses}<br>과목→요소: ${esc(m.bridge_element_source)}<br>과목→능력단위: ${esc(m.bridge_unit_source)}`;

  resize(); fit();
  statusEl.textContent = `노드 ${G.nodes.length.toLocaleString()} (+요소 ${m.node_counts.element.toLocaleString()}) · 엣지 ${G.edges.length.toLocaleString()} · 통합 과목-요소 ${m.edge_counts.course_element}`;
  loop();
})();
