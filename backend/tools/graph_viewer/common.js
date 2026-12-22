/*
common.js — 개요(index.html)와 상세(ego.html) 뷰어가 함께 쓰는 색·모양 정의와 데이터 로더.
데이터: backend/output/viz/graph.json (python -m app.graph.viz_export 로 생성)
*/
(function (global) {
  const DATA_URL = "../../output/viz/graph.json";

  // 한성대 = 따뜻한 계열, NCS = 차가운 계열, 통합 = 마젠타
  const TYPES = {
    department: { graph: "hansung", color: "#7c2d12", shape: "diamond", size: 7, name: "학부" },
    track:   { graph: "hansung", color: "#c2410c", shape: "square",  size: 6,   name: "트랙" },
    course:  { graph: "hansung", color: "#fb923c", shape: "circle",  size: 5,   name: "과목" },
    unit:    { graph: "ncs",     color: "#38bdf8", shape: "circle",  size: 3,   name: "능력단위" },
    segment: { graph: "ncs",     color: "#2563eb", shape: "hexagon", size: 5,   name: "세분류" },
    job:     { graph: "ncs",     color: "#3730a3", shape: "diamond", size: 5,   name: "직업" },
    element: { graph: "ncs",     color: "#64748b", shape: "circle",  size: 2.5, name: "능력단위요소" },
  };

  const EDGE_STYLES = {
    course_track: { color: "#d6a77a", group: "hansung", name: "과목-트랙" },
    dept_track:   { color: "#9a3412", group: "hansung", name: "학부-트랙" },
    job_segment:  { color: "#8aa4c8", group: "ncs",     name: "직업-세분류" },
    job_unit:     { color: "#8aa4c8", group: "ncs",     name: "직업-능력단위" },
    segment_unit: { color: "#8aa4c8", group: "ncs",     name: "세분류-능력단위" },
    unit_element: { color: "#8aa4c8", group: "ncs",     name: "능력단위-요소" },
    course_unit:  { color: "#d946ef", group: "bridge",  name: "과목-능력단위 (통합)" },
    course_element: { color: "#d946ef", group: "bridge", name: "과목-요소 (통합)" },
  };
  // 과목-요소 점수별 선 모양: 3점 실선, 2점 점선, 탈락(0~1점) 회색 점선
  const SCORE_STYLE = {
    3: { color: "#a21caf", dash: [] },
    2: { color: "#e879f9", dash: [6, 4] },
    rejected: { color: "#9ca3af", dash: [2, 3] },
  };

  const REGION_BG = { hansung: "#fff7ed", ncs: "#eff6ff", bridge: "#ffffff" };

  /** 캔버스에 모양 하나를 경로로 추가한다(beginPath/fill은 호출하는 쪽에서). */
  function shapePath(ctx, shape, x, y, r) {
    if (shape === "circle") {
      ctx.moveTo(x + r, y);
      ctx.arc(x, y, r, 0, Math.PI * 2);
    } else if (shape === "square") {
      ctx.rect(x - r, y - r, 2 * r, 2 * r);
    } else if (shape === "diamond") {
      const k = r * 1.3;
      ctx.moveTo(x, y - k); ctx.lineTo(x + k, y); ctx.lineTo(x, y + k); ctx.lineTo(x - k, y); ctx.closePath();
    } else if (shape === "hexagon") {
      const k = r * 1.15;
      for (let i = 0; i < 6; i++) {
        const a = Math.PI / 3 * i;
        const px = x + k * Math.cos(a), py = y + k * Math.sin(a);
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.closePath();
    }
  }

  /** SVG path 문자열(상세 뷰어 D3용). */
  function shapeSvg(shape, r) {
    if (shape === "circle") return `M${r},0A${r},${r} 0 1,1 ${-r},0A${r},${r} 0 1,1 ${r},0Z`;
    if (shape === "square") return `M${-r},${-r}H${r}V${r}H${-r}Z`;
    if (shape === "diamond") { const k = r * 1.3; return `M0,${-k}L${k},0L0,${k}L${-k},0Z`; }
    const k = r * 1.15, pts = [];
    for (let i = 0; i < 6; i++) pts.push(`${(k * Math.cos(Math.PI / 3 * i)).toFixed(2)},${(k * Math.sin(Math.PI / 3 * i)).toFixed(2)}`);
    return "M" + pts.join("L") + "Z";
  }

  function esc(s) {
    return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  /** graph.json을 읽어 조회용 색인을 붙여 돌려준다. */
  async function loadGraph() {
    const res = await fetch(DATA_URL);
    if (!res.ok) throw new Error(`${DATA_URL} 를 읽지 못했습니다 (${res.status}). backend 에서 python -m app.graph.viz_export 를 먼저 실행하세요.`);
    const data = await res.json();
    const byId = new Map(data.nodes.map((n) => [n.id, n]));
    const adj = new Map(data.nodes.map((n) => [n.id, []]));   // id -> [{edge, other}]
    for (const e of data.edges) {
      adj.get(e.s).push({ edge: e, other: e.d });
      adj.get(e.d).push({ edge: e, other: e.s });
    }
    const elName = new Map();
    for (const [unit, els] of Object.entries(data.elements)) for (const [k, name] of els) elName.set(k, { name, unit });
    const bridgeByCourse = new Map(), bridgeByUnit = new Map();
    for (const b of data.bridge_el) {
      const unit = b.el.split("#")[0];
      if (!bridgeByCourse.has(b.course)) bridgeByCourse.set(b.course, []);
      bridgeByCourse.get(b.course).push(b);
      if (!bridgeByUnit.has(unit)) bridgeByUnit.set(unit, []);
      bridgeByUnit.get(unit).push(b);
    }
    return { ...data, byId, adj, elName, bridgeByCourse, bridgeByUnit };
  }

  global.GV = { TYPES, EDGE_STYLES, SCORE_STYLE, REGION_BG, shapePath, shapeSvg, esc, loadGraph };
})(window);
