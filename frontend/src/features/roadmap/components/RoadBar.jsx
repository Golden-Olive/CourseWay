import { useEffect, useRef, useState } from 'react'

// 화면 아래 파도 위의 길. 출발 → 8개 학기 → 목표 직업, 부기는 현재 학기에 서 있다.
// 좌표는 시안(피그마)의 노드 위치를 그대로 옮긴 값이다 (가로·세로 모두 % 단위).
const XS = [4.0, 14.25, 24.5, 32.5, 41.75, 50.0, 60.1, 69.25, 79.9, 93.0]
const YS = [59.5, 56.0, 65.5, 53.4, 62.1, 73.3, 70.6, 61.4, 69.7, 57.0]
const POINTS = XS.length
// 걸을 때 번갈아 보여줄 자세: 왼발 → 가운데 → 오른발 → 가운데
const STEP = ['c1', 's', 'c2', 's']
// 걷는 속도(가로 길이의 %/초)와 발 바꾸는 간격(ms)
const WALK_SPEED = 0.01
const STEP_MS = 300
const x = (i) => XS[i]
const y = (i) => YS[i]

// upTo: 길을 몇 번째 점까지 그릴지 (지나온 구간만 따로 그릴 때 쓴다)
function roadPath(upTo = POINTS - 1) {
  const pts = XS.map((_, i) => [x(i), y(i)])
  let d = `M${pts[0][0]},${pts[0][1]}`
  for (let i = 0; i < upTo; i++) {
    const p0 = pts[i - 1] ?? pts[i]
    const p1 = pts[i]
    const p2 = pts[i + 1]
    const p3 = pts[i + 2] ?? p2
    d += ` C${p1[0] + (p2[0] - p0[0]) / 6},${p1[1] + (p2[1] - p0[1]) / 6} ${p2[0] - (p3[0] - p1[0]) / 6},${p2[1] - (p3[1] - p1[1]) / 6} ${p2[0]},${p2[1]}`
  }
  return d
}

export default function RoadBar({ labels, current, goal, focus = null, onWalk }) {
  // 상세 화면에서 학기를 보고 있으면 부기도 그 학기로 걸어간다 (닫으면 현재 학기로 돌아온다)
  const target = (focus ?? current) + 1
  const reduce = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const atRef = useRef(reduce ? target : 0)
  const [at, setAt] = useState(atRef.current)
  const [walking, setWalking] = useState(false)
  const [faceLeft, setFaceLeft] = useState(false)
  const [tick, setTick] = useState(0)
  const [dur, setDur] = useState(0)

  // 처음엔 출발점에 서 있다가, 같은 속도로 천천히 걸어서 목표 학기에 멈춘다
  useEffect(() => {
    if (reduce) {
      atRef.current = target
      setAt(target)
      return
    }
    let timer
    const hop = () => {
      const from = atRef.current
      if (from === target) return setWalking(false)
      const to = from + (target > from ? 1 : -1)
      const d = Math.hypot(x(to) - x(from), (y(to) - y(from)) * 0.08) / WALK_SPEED
      setFaceLeft(to < from)
      setDur(d)
      atRef.current = to
      setAt(to)
      timer = setTimeout(hop, d)
    }
    const start = setTimeout(() => {
      setWalking(true)
      hop()
    }, atRef.current === 0 ? 800 : 0)
    return () => {
      clearTimeout(start)
      clearTimeout(timer)
    }
  }, [target, reduce])

  useEffect(() => {
    onWalk?.(walking)
  }, [walking]) // eslint-disable-line react-hooks/exhaustive-deps

  // 걷는 동안만 발을 번갈아 움직인다
  useEffect(() => {
    if (!walking) return
    const id = setInterval(() => setTick((t) => t + 1), STEP_MS)
    return () => clearInterval(id)
  }, [walking])
  const pose = walking ? STEP[tick % STEP.length] : 's'
  const names = ['출발', ...labels, goal]
  return (
    <div className="roadbar" aria-hidden="true">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none">
        <defs>
          <clipPath id="road-reveal">
            <rect className="reveal" x="0" y="0" width="100" height="100" />
          </clipPath>
          {/* 부기가 걸어온 만큼만 하얗게 칠한다: 부기와 같은 속도로 너비가 늘고 줄어든다 */}
          <clipPath id="road-progress">
            <rect className="prog" x="0" y="0" height="100" style={{ width: `${x(at)}%`, transition: walking ? `width ${dur}ms linear` : 'none' }} />
          </clipPath>
        </defs>
        <path className="wave" d="M0,20 C9,18 17,6 28,7 C40,8 48,22 60,28 C74,34 88,9 100,3 L100,100 L0,100 Z" />
        <g clipPath="url(#road-reveal)">
          <path className="road-bed" d={roadPath()} vectorEffect="non-scaling-stroke" />
          <path className="road-done" clipPath="url(#road-progress)" d={roadPath()} vectorEffect="non-scaling-stroke" />
          <path className="road" d={roadPath()} vectorEffect="non-scaling-stroke" />
        </g>
      </svg>
      {names.map((name, i) => {
        const state = i === 0 ? 'done' : i - 1 < current ? 'done' : i - 1 === current ? 'now' : 'todo'
        const isGoal = i === POINTS - 1
        return (
          <div key={name + i} className={`node ${state} ${isGoal ? 'goal' : ''}${focus !== null && i - 1 === focus ? ' focus' : ''}`} style={{ left: `${x(i)}%`, top: `${y(i)}%`, '--n': i }}>
            {isGoal && (
              <svg className="flag" viewBox="0 0 44 44">
                <rect x="0" y="0" width="3" height="42" rx="1.5" fill="#fff" />
                <path className="flag-cloth" d="M3 1h37l-7 9 7 9H3z" />
              </svg>
            )}
            {state === 'now' && (
              <svg className="pin" viewBox="0 0 24 32" aria-hidden="true">
                <path fillRule="evenodd" d="M12 0C5.4 0 0 5.3 0 11.8 0 20 12 32 12 32s12-12 12-20.2C24 5.3 18.6 0 12 0zm0 7.6a4.4 4.4 0 1 1 0 8.8 4.4 4.4 0 0 1 0-8.8z" />
              </svg>
            )}
            <i />
            <span>{name}</span>
          </div>
        )
      })}
      <div className={`road-bugi${walking ? ' walking' : ''}`} style={{ '--face': faceLeft ? 1 : -1, left: `${x(at)}%`, top: `${y(at)}%`, transition: walking ? `left ${dur}ms linear, top ${dur}ms linear` : 'none' }}>
        {['s', 'c1', 'c2'].map((p) => (
          <img key={p} className={p === 's' ? 'base' : ''} src={`/pose-${p}.png`} alt="" style={{ opacity: pose === p ? 1 : 0 }} />
        ))}
      </div>
    </div>
  )
}
