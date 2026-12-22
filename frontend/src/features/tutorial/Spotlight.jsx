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

// 비출 곳(CSS 선택자, 배열 가능)의 사각형 목록 [{x,y,w,h}] (정수 좌표).
//   all: 선택자에 맞는 요소를 전부(기본은 첫 요소) / union: 모두를 하나의 사각형으로 합침 / clip: 이 요소 밖으로 나가지 않게 자른다(모달 안)
export function measureShapes(sel, { all = false, union = false, clip = null } = {}) {
  const rs = (Array.isArray(sel) ? sel : [sel])
    .flatMap((q) => (all ? [...document.querySelectorAll(q)] : [document.querySelector(q)]))
    .filter(Boolean)
    .map((el) => el.getBoundingClientRect())
    .filter((r) => r.width > 0 && r.height > 0)
  if (!rs.length) return []
  const pad = remPx() * 0.35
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

// 화면 전체 사각형에서 구멍마다 직사각형 부분 경로를 빼는 clip-path (evenodd)
const toPath = (list) => {
  let d = `M0 0H${innerWidth}V${innerHeight}H0Z`
  for (const r of list) {
    if (r.poly) d += `M${r.poly.map(([x, y]) => `${x} ${y}`).join('L')}Z`
    else d += `M${r.x} ${r.y}H${r.x + r.w}V${r.y + r.h}H${r.x}Z`
  }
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
            const xs = list.flatMap((q) => (q.poly ? q.poly.map((p) => p[0]) : [q.x, q.x + q.w]))
            const ys = list.flatMap((q) => (q.poly ? q.poly.map((p) => p[1]) : [q.y, q.y + q.h]))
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
