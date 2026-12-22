import { useEffect, useRef } from 'react'

// 한 장짜리 어둠에 구멍을 뚫어 비추는 곳을 보여 준다 (clip-path). 어둠이 한 장이라 조각 사이에 선이 생기지 않는다.
//   구멍은 정수 좌표의 직사각형이고 모서리는 항상 직각이다. 대상이 바뀌면 모션 없이 바로 바뀐다.
//   measure: 매 프레임 비출 곳들의 사각형 목록을 돌려주는 함수 (measureShapes). hold: true면 지금 대상을 그대로 둔다(화면을 맞추는 동안)
//   onBox: 구멍들을 모두 감싸는 영역({x,y,w,h})이 바뀔 때 부른다 (말풍선이 같이 움직이게)
export const remPx = () => parseFloat(getComputedStyle(document.documentElement).fontSize)

// 화면이 아직 나타나는 중인가: root 안에서 끝이 정해진 CSS 애니메이션(열리는 모션 등)이 돌고 있으면 true
export function animating(root) {
  const el = typeof root === 'string' ? document.querySelector(root) : root
  if (!el?.getAnimations) return false
  return el.getAnimations({ subtree: true }).some((a) => {
    if (a.playState !== 'running') return false
    const n = a.effect?.getComputedTiming?.()
    return !(n && n.iterations === Infinity) && a.constructor.name === 'CSSAnimation'
  })
}

// 요소의 사각형 (커졌다 작아지는 안내 모션 scale은 빼고 원래 크기 기준: 구멍이 같이 흔들리지 않게)
const rectOf = (el) => {
  const b = el.getBoundingClientRect()
  const s = parseFloat(getComputedStyle(el).scale)
  if (!s || s === 1 || !isFinite(s)) return b
  const w = b.width / s, h = b.height / s
  const l = b.left + (b.width - w) / 2, tp = b.top + (b.height - h) / 2
  return { left: l, top: tp, right: l + w, bottom: tp + h, width: w, height: h }
}

// 요소가 화면에 실제로 보이는 부분: 스크롤·잘림(overflow) 조상의 경계와 교집합. 보이는 부분이 없으면 null
const visibleRect = (el, strict = true) => {
  const b = rectOf(el)
  let l = b.left, t = b.top, r = b.right, bt = b.bottom
  for (let p = el.parentElement; p && p !== document.documentElement; p = p.parentElement) {
    const cs = getComputedStyle(p)
    if (cs.overflowX === 'visible' && cs.overflowY === 'visible') continue
    const q = p.getBoundingClientRect()
    if (cs.overflowX !== 'visible') { l = Math.max(l, q.left); r = Math.min(r, q.right) }
    if (cs.overflowY !== 'visible') { t = Math.max(t, q.top); bt = Math.min(bt, q.bottom) }
  }
  l = Math.max(l, 0); t = Math.max(t, 0); r = Math.min(r, innerWidth); bt = Math.min(bt, innerHeight)
  if (r <= l || bt <= t) return null
  // 잘려서 일부만 보이는 요소는 아예 잡지 않는다 (줄 높이·너비가 2px 넘게 잘리면 제외)
  if (strict && b.width - (r - l) > 2 || b.height - (bt - t) > 2) return null
  return { left: l, top: t, right: r, bottom: bt, width: r - l, height: bt - t }
}

// 비출 곳(CSS 선택자, 배열 가능)의 사각형 목록 [{x,y,w,h}] (정수 좌표).
//   all: 선택자에 맞는 요소를 전부(기본은 첫 요소) / union: 모두를 하나의 사각형으로 합침 / clip: 이 요소 밖으로 나가지 않게 자른다(모달 안)
export function measureShapes(sel, { all = false, union = false, clip = null, pad: padOpt, visible = false } = {}) {
  const rs = (Array.isArray(sel) ? sel : [sel])
    .flatMap((q) => (all ? [...document.querySelectorAll(q)] : [document.querySelector(q)]))
    .filter(Boolean)
    .map((el) => (visible ? visibleRect(el, visible !== 'clip') : rectOf(el)))
    .filter((r) => r && r.width > 0 && r.height > 0)
  if (!rs.length) return []
  const pad = padOpt ?? remPx() * 0.5
  const c = clip ? document.querySelector(clip)?.getBoundingClientRect() : null
  const L = c ? c.left : 0, T = c ? c.top : 0, R = c ? c.right : innerWidth, B = c ? c.bottom : innerHeight
  const mk = (l, t, r, b) => {
    const x = Math.round(Math.max(l - pad, L)), y = Math.round(Math.max(t - pad, T))
    const x2 = Math.round(Math.min(r + pad, R)), y2 = Math.round(Math.min(b + pad, B))
    return { x, y, w: Math.max(0, x2 - x), h: Math.max(0, y2 - y) }
  }
  if (union) return [mk(Math.min(...rs.map((r) => r.left)), Math.min(...rs.map((r) => r.top)), Math.max(...rs.map((r) => r.right)), Math.max(...rs.map((r) => r.bottom)))]
  return rs.map((r) => mk(r.left, r.top, r.right, r.bottom))
}

// 아래 길 단계 전용: 길의 파도 윤곽에 길 위의 상상부기를 합친 구멍 하나. 파도 윗선 가운데 부기가 선 폭만큼은 부기 윗변까지 올려서
//   (겹쳐서 어둡게 비는 곳이 없도록) 하나의 다각형으로 만든다. 윤곽을 못 읽으면 빈 목록을 돌려줘서 직사각형으로 돌아가게 한다.
export function measureRoad() {
  const wave = document.querySelector('.roadbar .wave')
  const m = wave?.getScreenCTM?.()
  if (!wave || !m) return []
  const len = wave.getTotalLength()
  const COUNT = 160
  const W = innerWidth, H = innerHeight
  let pts = []
  for (let i = 0; i < COUNT; i++) {
    const p = wave.getPointAtLength((len * i) / COUNT)
    pts.push([m.a * p.x + m.c * p.y + m.e, m.b * p.x + m.d * p.y + m.f])
  }
  if (pts.some(([x, y]) => !isFinite(x) || !isFinite(y))) return []
  const top = Math.min(...pts.map((p) => p[1]))
  const bottom = Math.max(...pts.map((p) => p[1]))
  const b = document.querySelector('.roadbar .road-bugi')?.getBoundingClientRect()
  if (b && b.width > 0) {
    const pad = remPx() * 0.35
    const x0 = b.left - pad, x1 = b.right + pad, y0 = b.top - pad
    const limit = top + (bottom - top) * 0.8 // 위쪽 윤곽(파도 윗선)만
    let k = pts.findIndex((p, i) => i > 0 && p[1] >= limit)
    if (k < 2) k = 0
    if (k) {
      const topRun = pts.slice(0, k)
      const rest = pts.slice(k)
      const yAt = (x) => {
        for (let i = 1; i < topRun.length; i++) {
          const [ax, ay] = topRun[i - 1], [bx, by] = topRun[i]
          if (x <= bx) return bx === ax ? by : ay + ((by - ay) * (x - ax)) / (bx - ax)
        }
        return topRun[topRun.length - 1][1]
      }
      const a = Math.max(x0, topRun[0][0]), c = Math.min(x1, topRun[topRun.length - 1][0])
      if (c > a) {
        const inside = topRun.filter(([x]) => x > a && x < c)
        const yTop = Math.min(y0, yAt(a), yAt(c), ...inside.map((p) => p[1]))
        // 부기 양옆은 정확한 수직선: 파도 위의 점 → 부기 윗변의 점
        const run = [...topRun.filter(([x]) => x <= a), [a, yAt(a)], [a, yTop], [c, yTop], [c, yAt(c)], ...topRun.filter(([x]) => x >= c)]
        pts = [...run, ...rest]
      }
    }
  }
  return [{ poly: pts.map(([x, y]) => [Math.round(Math.min(Math.max(x, 0), W)), Math.round(Math.min(Math.max(y, 0), H))]) }]
}

// 겹치는 직사각형들을 겹침 없는 직사각형들로 합친다. evenodd에서는 겹친 곳이 도로 어두워져서
//   (이웃한 과목 줄끼리, 덧붙인 구멍끼리 여백이 겹치면 그 부분이 가려진다) 먼저 합집합으로 만든다.
const mergeRects = (rects) => {
  const rs = rects.filter((r) => r.w > 0 && r.h > 0)
  if (rs.length < 2) return rs
  const ys = [...new Set(rs.flatMap((r) => [r.y, r.y + r.h]))].sort((a, b) => a - b)
  const bands = []
  for (let k = 0; k < ys.length - 1; k++) {
    const y0 = ys[k], y1 = ys[k + 1]
    const iv = rs.filter((r) => r.y <= y0 && r.y + r.h >= y1).map((r) => [r.x, r.x + r.w]).sort((a, b) => a[0] - b[0])
    const m = []
    for (const [a, b] of iv) {
      if (m.length && a <= m[m.length - 1][1]) m[m.length - 1][1] = Math.max(m[m.length - 1][1], b)
      else m.push([a, b])
    }
    const key = m.map((q) => q.join(',')).join(';')
    const last = bands[bands.length - 1]
    if (last && last.key === key && last.y1 === y0) last.y1 = y1
    else if (m.length) bands.push({ key, m, y0, y1 })
  }
  return bands.flatMap((b) => b.m.map(([a, c]) => ({ x: a, y: b.y0, w: c - a, h: b.y1 - b.y0 })))
}

// 화면 전체 사각형에서 구멍마다 직사각형 부분 경로를 빼는 clip-path (evenodd)
const toPath = (list) => {
  let d = `M0 0H${innerWidth}V${innerHeight}H0Z`
  for (const r of list.filter((q) => q.poly)) d += `M${r.poly.map(([x, y]) => `${x} ${y}`).join('L')}Z`
  for (const r of mergeRects(list.filter((q) => !q.poly))) d += `M${r.x} ${r.y}H${r.x + r.w}V${r.y + r.h}H${r.x}Z`
  return `path(evenodd, '${d}')`
}

export default function Spotlight({ measure, hold = false, onBox }) {
  const el = useRef(null)
  const tgt = useRef(null)
  const last = useRef('')
  const keep = useRef({ measure, hold, onBox })
  keep.current = { measure, hold, onBox }

  useEffect(() => {
    let raf = 0
    const tick = () => {
      const { measure: me, hold: ho, onBox: ob } = keep.current
      if (!ho || !tgt.current) {
        // 대상을 못 찾으면 이전 구멍을 남기지 않고 전체를 어둡게 한다 (화면을 맞추는 중에는 hold로 이전 구멍을 유지)
        const s = me()
        if (s && s.length) tgt.current = s
        else if (!ho) tgt.current = [] // 대상이 없으면 전체를 어둡게 (이전 구멍을 남기지 않는다)
      }
      const list = tgt.current
      if (list) {
        const str = toPath(list)
        if (str !== last.current && el.current) {
          el.current.style.clipPath = str
          el.current.style.webkitClipPath = str
          last.current = str
          if (ob && !list.length) ob(null)
          else if (ob) {
            const real = list.filter((q) => !q.ghost) // 덧붙인 구멍(ghost)은 안내 박스 자리 계산에서 뺀다
            const xs = real.flatMap((q) => (q.poly ? q.poly.map((p) => p[0]) : [q.x, q.x + q.w]))
            const ys = real.flatMap((q) => (q.poly ? q.poly.map((p) => p[1]) : [q.y, q.y + q.h]))
            const l = Math.min(...xs), t = Math.min(...ys), r = Math.max(...xs), b = Math.max(...ys)
            ob({ x: l, y: t, w: r - l, h: b - t })
          }
        }
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [])

  // 대상을 아직 못 찾았으면 어둠을 깔지 않는다 (clip-path가 없는 동안 투명하게)
  return <div ref={el} className="tut-dim" style={{ clipPath: 'path(evenodd, \'M0 0Z\')' }} />
}
