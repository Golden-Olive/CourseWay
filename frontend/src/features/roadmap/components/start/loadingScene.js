// 로딩 그림: 입체로 도는 노드 그래프의 신호가 가운데 코어로 모이고, 모이는 순간(박자) 코어가 튀며 고리와 빛줄기가 퍼진다.
//   draw(ctx, t)는 시각 t(초)의 한 장면을 560×240 좌표로 그린다. 상태가 없어 언제든 같은 t면 같은 그림이다.
export const WIDTH = 560
export const HEIGHT = 240

const BEAT = 2.4 // 박자 간격(초)
const CX = WIDTH / 2
const CY = HEIGHT / 2
const RX = 205 // 그래프의 가로·세로 반지름
const RY = 84
const DEPTH = 640 // 원근 정도. 클수록 평평하다
const COUNT = 22
const SIGNALS = 7 // 박자마다 코어로 모이는 신호 수

const blue = (a) => `rgba(15, 91, 232, ${a})`
const clamp = (v) => Math.min(1, Math.max(0, v))
const easeOut = (v) => 1 - (1 - v) ** 4

// 구 위에 고르게 놓은 점과, 점마다 가까운 두 점을 잇는 선
const NODES = Array.from({ length: COUNT }, (_, i) => {
  const y = 1 - ((i + 0.5) / COUNT) * 2
  const r = Math.sqrt(1 - y * y)
  const a = i * Math.PI * (3 - Math.sqrt(5))
  return { x: r * Math.cos(a), y, z: r * Math.sin(a), size: 3.2 + ((i * 7) % 5) * 0.7, hollow: i % 3 === 0 }
})
const EDGES = [
  ...new Set(
    NODES.flatMap((n, i) =>
      NODES.map((m, j) => [j, (n.x - m.x) ** 2 + (n.y - m.y) ** 2 + (n.z - m.z) ** 2])
        .filter(([j]) => j !== i)
        .sort((a, b) => a[1] - b[1])
        .slice(0, 2)
        .map(([j]) => (i < j ? `${i}-${j}` : `${j}-${i}`)),
    ),
  ),
].map((key) => key.split('-').map(Number))

function dot(ctx, x, y, r) {
  ctx.beginPath()
  ctx.arc(x, y, r, 0, Math.PI * 2)
}

// 회전한 점들의 화면 위치. 박자마다 빠르게 돌고 천천히 잦아든다
function project(t, beat, phase, kick) {
  const spin = 0.3 * t + 1.15 * (beat + easeOut(phase))
  const tilt = 0.3 * Math.sin(t * 0.7)
  const grow = 1 + 0.1 * kick
  const [cs, ss, ct, st] = [Math.cos(spin), Math.sin(spin), Math.cos(tilt), Math.sin(tilt)]
  return NODES.map((n) => {
    const x = n.x * cs + n.z * ss
    const z0 = n.z * cs - n.x * ss
    const y = n.y * ct - z0 * st
    const z = n.y * st + z0 * ct // 1에 가까울수록 앞
    const k = (DEPTH / (DEPTH - z * RX)) * grow
    return { ...n, px: CX + x * RX * 0.86 * k, py: CY + y * RY * 0.86 * k, z, k, near: (z + 1) / 2 }
  })
}

function drawNodes(ctx, nodes) {
  for (const n of nodes) {
    dot(ctx, n.px, n.py, n.size * n.k)
    if (n.hollow) {
      ctx.fillStyle = '#fff'
      ctx.fill()
      ctx.strokeStyle = blue(0.25 + 0.75 * n.near)
      ctx.lineWidth = 2
      ctx.stroke()
    } else {
      ctx.fillStyle = '#fff' // 뒤의 선·코어와 붙어 보이지 않게 흰 테를 두른다
      dot(ctx, n.px, n.py, n.size * n.k + 1.5)
      ctx.fill()
      ctx.fillStyle = blue(0.15 + 0.8 * n.near ** 1.5)
      dot(ctx, n.px, n.py, n.size * n.k)
      ctx.fill()
    }
  }
}

// 노드에서 코어로 휘어 들어가는 신호와 꼬리. 갈수록 빨라져 박자에 맞춰 닿는다
function drawSignals(ctx, points, beat, phase) {
  for (let i = 0; i < SIGNALS; i++) {
    const from = points[(i * 3 + beat * 5) % COUNT]
    const p = clamp((phase - 0.4 - i * 0.03) / (0.6 - i * 0.03))
    if (p <= 0) continue
    const bend = i % 2 ? 0.35 : -0.35
    const qx = (from.px + CX) / 2 - (CY - from.py) * bend
    const qy = (from.py + CY) / 2 + (CX - from.px) * bend * 0.5
    const at = (v) => {
      const u = clamp(v) ** 2.2
      return [(1 - u) ** 2 * from.px + 2 * u * (1 - u) * qx + u * u * CX, (1 - u) ** 2 * from.py + 2 * u * (1 - u) * qy + u * u * CY]
    }
    for (let k = 0; k < 10; k++) {
      const a = 1 - k / 10
      ctx.lineCap = k ? 'butt' : 'round' // 꼬리 마디가 겹쳐 점처럼 보이지 않게
      ctx.beginPath()
      ctx.moveTo(...at(p - k * 0.022))
      ctx.lineTo(...at(p - (k + 1) * 0.022))
      ctx.strokeStyle = blue(a * 0.9)
      ctx.lineWidth = 0.6 + 2.6 * a
      ctx.stroke()
    }
  }
}

// 물방울처럼 일렁이는 코어. 박자 직전에 움츠렸다가 튄다
function drawCore(ctx, t, phase, kick) {
  const r = 17 + 9 * kick - 4 * clamp((phase - 0.7) / 0.3)
  const wobble = 0.05 + 0.13 * kick
  ctx.beginPath()
  for (let i = 0; i <= 60; i++) {
    const a = (i / 60) * Math.PI * 2
    const d = r * (1 + wobble * (Math.sin(a * 3 + t * 3.1) + 0.6 * Math.sin(a * 2 - t * 2.3)))
    ctx.lineTo(CX + d * Math.cos(a), CY + d * Math.sin(a))
  }
  ctx.closePath()
  ctx.fillStyle = blue(1)
  ctx.fill()
  // 금속 표면의 반사광
  ctx.beginPath()
  ctx.arc(CX, CY, r * 0.62, Math.PI * 1.08 + 0.3 * Math.sin(t), Math.PI * 1.55 + 0.3 * Math.sin(t))
  ctx.strokeStyle = 'rgba(255, 255, 255, .9)'
  ctx.lineWidth = r * 0.15
  ctx.stroke()
}

export function draw(ctx, t) {
  const beat = Math.floor(t / BEAT)
  const phase = t / BEAT - beat // 0 = 신호가 코어에 닿은 순간
  const kick = Math.exp(-phase * 7) * clamp(phase / 0.03)
  const points = project(t, beat, phase, kick)

  ctx.clearRect(0, 0, WIDTH, HEIGHT)
  ctx.lineCap = 'round'

  const glow = ctx.createRadialGradient(CX, CY, 0, CX, CY, 115)
  glow.addColorStop(0, blue(0.14 + 0.2 * kick))
  glow.addColorStop(1, blue(0))
  ctx.fillStyle = glow
  ctx.fillRect(CX - 115, 0, 230, HEIGHT)

  ctx.lineWidth = 1.2
  for (const [i, j] of EDGES) {
    const [a, b] = [points[i], points[j]]
    ctx.beginPath()
    ctx.moveTo(a.px, a.py)
    ctx.lineTo(b.px, b.py)
    ctx.strokeStyle = blue(0.08 + 0.3 * ((a.near + b.near) / 2) ** 2)
    ctx.stroke()
  }
  const sorted = [...points].sort((a, b) => a.z - b.z)
  drawNodes(ctx, sorted.filter((n) => n.z < 0))

  // 박자: 기울어진 고리 둘과 가로 빛줄기
  for (const delay of [0, 0.09]) {
    const p = clamp((phase - delay) / 0.5)
    if (p <= 0 || p >= 1) continue
    const r = 20 + 215 * easeOut(p)
    ctx.beginPath()
    ctx.ellipse(CX, CY, r, r * 0.36, -0.16, 0, Math.PI * 2)
    ctx.strokeStyle = blue(0.75 * (1 - p) ** 2)
    ctx.lineWidth = 0.6 + 2.4 * (1 - p)
    ctx.stroke()
  }
  if (phase < 0.3) {
    const p = phase / 0.3
    const w = 270 * easeOut(p)
    const ray = ctx.createLinearGradient(CX - w, 0, CX + w, 0)
    ray.addColorStop(0, blue(0))
    ray.addColorStop(0.5, blue(0.8 * (1 - p)))
    ray.addColorStop(1, blue(0))
    ctx.fillStyle = ray
    ctx.fillRect(CX - w, CY - 1, w * 2, 2)
  }

  drawSignals(ctx, points, beat, phase)
  drawCore(ctx, t, phase, kick)
  drawNodes(ctx, sorted.filter((n) => n.z >= 0))
}
