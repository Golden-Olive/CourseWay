import { useEffect, useState } from 'react'

// 새 메인페이지 오른쪽의 길: 부기가 오른쪽 위 출발점에서 왼쪽 아래 깃발(목표)을 향해 길을 따라 내려오고, 현재 학기 지점에 선다.
// 진한 파랑은 부기가 걸어온 길(출발점~부기), 연한 파랑은 남은 길이다. 색이 바뀌는 곳은 부기 발밑 길 한가운데다.
// 좌표는 시안(home_main_A3_text.svg)을 옮긴 값이다. 무대는 1920x1000 단위, 1단위 = 1/16rem
const W = 1920
const H = 1000
const N = 10 // 깃발(0) + 8개 학기 + 출발점(9)
const PTS = Array.from({ length: N }, (_, i) => [1030 + (830 * i) / 9, 910 - (780 * i) / 9 + 45 * Math.sin((i / 9) * Math.PI * 3)])
const ROAD_W = 64
const BUGI_H = 270 // 부기 키(단위)
const BUGI_W = (BUGI_H * 587) / 823
// 걸을 때 번갈아 보여줄 자세: 왼발 → 가운데 → 오른발 → 가운데
const STEP = ['c1', 's', 'c2', 's']
const WALK_SPEED = 0.26 // 단위/ms
const STEP_MS = 300

// 점들을 부드럽게 잇는 길 (Catmull-Rom)
function roadPath(pts) {
  let d = `M${pts[0][0]},${pts[0][1]}`
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] ?? pts[i]
    const p1 = pts[i]
    const p2 = pts[i + 1]
    const p3 = pts[i + 2] ?? p2
    d += ` C${p1[0] + (p2[0] - p0[0]) / 6},${p1[1] + (p2[1] - p0[1]) / 6} ${p2[0] - (p3[0] - p1[0]) / 6},${p2[1] - (p3[1] - p1[1]) / 6} ${p2[0]},${p2[1]}`
  }
  return d
}
const ROAD = roadPath(PTS)
const FROM_START = roadPath([...PTS].reverse()) // 출발점에서 깃발 쪽으로 그린 같은 길: 걸어온 길 길이를 재기 쉽다

// 길의 길이와 각 점이 출발점에서 몇 단위 떨어져 있는지 (브라우저에서 한 번만 잰다)
let geo
function getGeo() {
  if (geo) return geo
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path')
  path.setAttribute('d', FROM_START)
  const length = path.getTotalLength()
  // 점 k(깃발 쪽이 0)가 놓인 길이: 길을 1단위씩 훑어 가장 가까운 곳을 찾는다
  const node = PTS.map(([x, y]) => {
    let best = 0
    let bestD = Infinity
    for (let s = 0; s <= length; s += 1) {
      const p = path.getPointAtLength(s)
      const dd = (p.x - x) ** 2 + (p.y - y) ** 2
      if (dd < bestD) {
        bestD = dd
        best = s
      }
    }
    return best
  })
  geo = { path, length, node }
  return geo
}

let playedFor = null // 같은 사람이 이 화면으로 다시 올 때는 걷지 않고 바로 서 있다 (새로고침하면 다시 걷는다)

// target: 학기 진행 (1 = 1-1학기 … 8 = 4-2학기). 부기는 출발점에서 target칸 내려온 점에 선다
export default function HomeRoad({ target, who }) {
  const g = getGeo()
  const goal = N - 1 - Math.max(0, Math.min(8, target)) // 부기가 멈출 점 번호 (깃발 쪽이 0)
  const goalLen = g.node[goal]
  const reduce = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const [animate] = useState(() => !reduce && playedFor !== who)
  const [dist, setDist] = useState(animate ? 0 : goalLen) // 출발점에서 부기까지 걸어온 길이
  const [walking, setWalking] = useState(false)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    playedFor = who // 렌더 중에 바꾸면 개발 모드(StrictMode)의 두 번째 렌더에서 걷기가 꺼진다
  }, [who])

  // 출발점에서 잠깐 서 있다가, 같은 속도로 길을 따라 걸어 내려와 현재 학기에 멈춘다
  useEffect(() => {
    if (!animate) return
    let raf
    let t0 = 0
    const start = setTimeout(() => {
      setWalking(true)
      const frame = (t) => {
        t0 ||= t
        const d = Math.min(goalLen, (t - t0) * WALK_SPEED)
        setDist(d)
        if (d < goalLen) raf = requestAnimationFrame(frame)
        else setWalking(false)
      }
      raf = requestAnimationFrame(frame)
    }, 200)
    return () => {
      clearTimeout(start)
      cancelAnimationFrame(raf)
    }
  }, [goalLen, animate])

  // 걷는 동안만 발을 번갈아 움직인다
  useEffect(() => {
    if (!walking) return
    const id = setInterval(() => setTick((t) => t + 1), STEP_MS)
    return () => clearInterval(id)
  }, [walking])
  const pose = walking ? STEP[tick % STEP.length] : 's'
  const here = g.path.getPointAtLength(dist)
  const u = (v) => `${v / 16}rem`

  return (
    <div className="mh-road" aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <filter id="mh-glow" x="-10%" y="-10%" width="120%" height="120%">
            <feDropShadow dx="0" dy="10" stdDeviation="12" floodColor="#0f5be8" floodOpacity="0.22" />
          </filter>
          <linearGradient id="mh-walked" gradientUnits="userSpaceOnUse" x1="0" y1={H} x2={W} y2="0">
            <stop offset="0" stopColor="#1a67f0" />
            <stop offset="1" stopColor="#0a3fae" />
          </linearGradient>
        </defs>
        <g filter="url(#mh-glow)">
          <path d={ROAD} fill="none" stroke="#dce8fb" strokeWidth={ROAD_W} strokeLinecap="round" />
          {/* 걸어온 길: 출발점에서 부기까지. 끝이 둥글게 부기 발밑 길 한가운데에서 끝난다 */}
          <path d={FROM_START} fill="none" stroke="url(#mh-walked)" strokeWidth={ROAD_W} strokeLinecap="round" strokeDasharray={`${dist} ${g.length + ROAD_W}`} />
        </g>
        {/* 길 가운데 흰 점선: 진한 구간과 연한 구간 모두 이어진다 */}
        <path d={ROAD} fill="none" stroke="#fff" strokeOpacity=".9" strokeWidth="3" strokeDasharray="9 12" />
        {/* 학기 원(1-1 ~ 4-2): 지나온 학기는 진한 파랑 채움에 흰 테두리, 남은 학기는 흰 채움에 연한 테두리 */}
        {PTS.slice(1, N - 1).map(([x, y], k) => {
          const done = g.node[k + 1] <= dist + 1
          return <circle key={k} cx={x} cy={y} r="17" fill={done ? '#0a3fae' : '#fff'} stroke={done ? '#fff' : '#a9c3f2'} strokeWidth="6" />
        })}
        {/* 학기 글자(1-1 ~ 4-2): 길 오른쪽 아래 바깥에 두어 길·점선·부기와 겹치지 않는다. 지나온 학기는 진하게 */}
        {PTS.slice(1, N - 1).map(([x, y], k) => {
          const i = k + 1
          const sem = N - 1 - i // 1 ~ 8
          const done = g.node[i] <= dist + 1
          const dx = PTS[i + 1][0] - PTS[i - 1][0]
          const dy = PTS[i + 1][1] - PTS[i - 1][1]
          const len = Math.hypot(dx, dy)
          let nx = -dy / len
          let ny = dx / len
          if (ny < 0) [nx, ny] = [-nx, -ny] // 길 아래쪽(오른쪽 아래) 방향
          return (
            <text key={`l${k}`} x={x + nx * 56} y={y + ny * 56} textAnchor="middle" dominantBaseline="central" fontSize="22" fontWeight="700" fill={done ? '#0f5be8' : '#8a9bbd'}>
              {`${Math.ceil(sem / 2)}-${((sem - 1) % 2) + 1}`}
            </text>
          )
        })}
        {/* 목표 깃발 (왼쪽 아래 끝) */}
        <rect x={PTS[0][0] - 4} y={PTS[0][1] - 150} width="8" height="132" rx="4" fill="#0b3a9e" />
        <path d={`M${PTS[0][0] + 4} ${PTS[0][1] - 150}h88l-15 22 15 22h-88z`} fill="#0f5be8" />
        <circle cx={PTS[0][0]} cy={PTS[0][1]} r="26" fill="#fff" stroke="#0b3a9e" strokeWidth="7" />
        {/* 출발점 (오른쪽 위, 빈 원) */}
        <circle cx={PTS[N - 1][0]} cy={PTS[N - 1][1]} r="26" fill="#fff" stroke="#0a3fae" strokeWidth="7" />
      </svg>
      <div className="mh-bugi" style={{ left: u(here.x), top: u(here.y + 6), width: u(BUGI_W), height: u(BUGI_H) }}>
        <div className="mh-bugi-shadow" />
        {['s', 'c1', 'c2'].map((p) => (
          <img key={p} src={`/pose-${p}.png`} alt="" style={{ opacity: pose === p ? 1 : 0 }} />
        ))}
      </div>
    </div>
  )
}
