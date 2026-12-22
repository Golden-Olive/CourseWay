/*
graph-render.js — 상세(ego) 뷰어의 D3 렌더러. MailGrapher graph-render.js의 확대/축소·드래그·툴팁 구조를 따르되,
노드 모양·색은 common.js(GV.TYPES), 위치는 종류별 열(forceX)에 묶어 두 그래프와 통합 영역이 섞이지 않게 한다.
의존성: window.d3 (v7), window.GV
*/
(function (global) {
  const { TYPES, EDGE_STYLES, SCORE_STYLE, shapeSvg, esc } = GV;

  // 왼쪽부터: 트랙 | 과목 | (통합) 요소 | 능력단위 | 세분류 | 직업
  const COLUMN = { department: -3.3, track: -2.2, course: -1.1, element: 0, unit: 1.1, segment: 2.2, job: 3.3 };
  const R = { department: 12, track: 11, course: 10, element: 6, unit: 9, segment: 9, job: 9 };

  function edgeStyle(e) {
    if (e.type === "course_element") {
      const st = e.rejected ? SCORE_STYLE.rejected : SCORE_STYLE[e.score];
      return { color: st.color, dash: st.dash.join(","), width: 2, opacity: 0.9 };
    }
    if (e.type === "course_unit") return { color: EDGE_STYLES.course_unit.color, dash: "", width: 1 + e.weight * 5, opacity: 0.25 + e.coverage * 0.5 };
    return { color: EDGE_STYLES[e.type].color, dash: "", width: 1.2, opacity: 0.6 };
  }

  function renderGraph(svgEl, data, opts = {}) {
    const tip = document.getElementById("tooltip");
    const showTip = (html, ev) => { tip.innerHTML = html; tip.style.display = "block"; moveTip(ev); };
    const moveTip = (ev) => {
      let x = ev.clientX + 14, y = ev.clientY + 14;
      if (x + 330 > window.innerWidth) x = ev.clientX - 340;
      tip.style.left = x + "px"; tip.style.top = y + "px";
    };
    const hideTip = () => { tip.style.display = "none"; };

    const svg = d3.select(svgEl);
    svg.selectAll("*").remove();
    const { width: w, height: h } = svgEl.getBoundingClientRect();
    const colW = Math.max(200, w / 6.5);
    const g = svg.append("g");
    const zoom = d3.zoom().scaleExtent([0.1, 4]).on("zoom", (e) => g.attr("transform", e.transform));
    svg.call(zoom);

    // 열 배경(영역 구분)
    const present = new Set(data.nodes.map((n) => n.t));
    const bands = [
      { key: "hansung", from: -3.8, to: -0.55, color: "#fff7ed", title: "한성대" },
      { key: "bridge", from: -0.55, to: 0.55, color: "#fdf4ff", title: "통합 (요소 판정)" },
      { key: "ncs", from: 0.55, to: 3.9, color: "#eff6ff", title: "NCS" },
    ];
    const bg = g.append("g");
    for (const b of bands) {
      bg.append("rect").attr("x", b.from * colW).attr("y", -5000).attr("width", (b.to - b.from) * colW).attr("height", 10000).attr("fill", b.color);
      bg.append("text").attr("x", b.from * colW + 8).attr("y", -h / 2 + 24).text(b.title).attr("fill", "#6b7280").attr("font-weight", 700).attr("font-size", 14);
    }
    for (const [t, c] of Object.entries(COLUMN)) if (present.has(t)) {
      bg.append("text").attr("x", c * colW).attr("y", -h / 2 + 44).attr("text-anchor", "middle").text(TYPES[t].name).attr("fill", "#9ca3af").attr("font-size", 12);
    }

    const sim = d3.forceSimulation(data.nodes)
      .force("link", d3.forceLink(data.edges).id((d) => d.id).distance(colW * 0.9).strength(0.05))
      .force("x", d3.forceX((d) => COLUMN[d.t] * colW).strength(1))
      .force("y", d3.forceY(0).strength(0.04))
      .force("charge", d3.forceManyBody().strength(-60))
      .force("collide", d3.forceCollide((d) => R[d.t] + 9));

    const link = g.append("g").selectAll("line").data(data.edges).join("line")
      .each(function (d) {
        const st = edgeStyle(d);
        d3.select(this).attr("stroke", st.color).attr("stroke-width", st.width).attr("stroke-opacity", st.opacity).attr("stroke-dasharray", st.dash || null);
      })
      .style("cursor", "pointer")
      .on("mouseover", (ev, d) => {
        d3.select(ev.currentTarget).attr("stroke-opacity", 1);
        let body = "";
        if (d.type === "course_element") body = `<div>점수 <b>${d.score}</b>${d.rejected ? " (탈락)" : ""} · sim ${d.sim.toFixed(3)}</div>${d.ev ? `<div class="ev">${esc(d.ev)}</div>` : ""}`;
        else if (d.type === "course_unit") body = `<div>weight ${d.weight} · coverage ${d.coverage} (${d.n_high}/${d.n_el}) · 최고 ${d.max}점</div>`;
        showTip(`<div class="meta">${EDGE_STYLES[d.type].name}</div><b>${esc(d.source.label)}</b> → <b>${esc(d.target.label)}</b>${body}`, ev);
      })
      .on("mousemove", moveTip)
      .on("mouseout", (ev, d) => { d3.select(ev.currentTarget).attr("stroke-opacity", edgeStyle(d).opacity); hideTip(); });

    const node = g.append("g").selectAll("g").data(data.nodes).join("g")
      .call(d3.drag()
        .on("start", (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
        .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
        .on("end", (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null; }));

    node.append("path")
      .attr("d", (d) => shapeSvg(TYPES[d.t].shape, R[d.t] + (d.center ? 5 : 0)))
      .attr("fill", (d) => TYPES[d.t].color)
      .attr("stroke", (d) => (d.center ? "#111827" : "#fff")).attr("stroke-width", (d) => (d.center ? 2.5 : 1.5))
      .style("cursor", "pointer")
      .on("mouseover", (ev, d) => {
        showTip(`<span class="tag" style="background:${TYPES[d.t].color}">${TYPES[d.t].name}</span><b>${esc(d.label)}</b><div class="meta">${esc(d.code || "")}</div>${d.desc ? `<div class="meta">${esc(d.desc)}</div>` : ""}`, ev);
      })
      .on("mousemove", moveTip)
      .on("mouseout", hideTip)
      .on("click", (ev, d) => opts.onClick && opts.onClick(d));

    node.append("text")
      .text((d) => (d.label.length > 24 ? d.label.slice(0, 24) + "…" : d.label))
      .attr("x", (d) => (d.t === "department" || d.t === "track" || d.t === "course" ? -(R[d.t] + 4) : R[d.t] + 4))
      .attr("text-anchor", (d) => (d.t === "department" || d.t === "track" || d.t === "course" ? "end" : "start"))
      .attr("dominant-baseline", "middle")
      .attr("font-size", 11).attr("font-weight", (d) => (d.center ? 700 : 400))
      .attr("paint-order", "stroke").attr("stroke", "#fff").attr("stroke-width", 3)
      .style("pointer-events", "none");

    sim.on("tick", () => {
      link.attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y).attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y);
      node.attr("transform", (d) => `translate(${d.x},${d.y})`);
    });

    // 처음 한 번 화면에 맞춤
    svg.call(zoom.transform, d3.zoomIdentity.translate(w / 2 - 0.5 * colW, h / 2).scale(0.9));
    sim.on("end.fit", () => {
      const xs = data.nodes.map((d) => d.x), ys = data.nodes.map((d) => d.y);
      const x0 = Math.min(...xs) - 200, x1 = Math.max(...xs) + 200, y0 = Math.min(...ys) - 60, y1 = Math.max(...ys) + 60;
      const k = Math.min(1.2, w / (x1 - x0), h / (y1 - y0));
      svg.transition().duration(400).call(zoom.transform, d3.zoomIdentity.translate(w / 2 - (x0 + x1) / 2 * k, h / 2 - (y0 + y1) / 2 * k).scale(k));
      sim.on("end.fit", null);
    });
    return sim;
  }

  global.renderGraph = renderGraph;
})(window);
