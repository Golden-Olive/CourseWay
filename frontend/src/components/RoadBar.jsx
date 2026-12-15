// 화면 아래 파도 위의 길. 출발 → 8개 학기 → 목표 직업, 부기는 현재 학기에 서 있다.
const POINTS = 10
const x = (i) => 5 + (i / (POINTS - 1)) * 90
const y = (i) => 62 + 8 * Math.sin(i * 1.15 + 0.4)

function roadPath() {
  const pts = Array.from({ length: POINTS }, (_, i) => [x(i), y(i)])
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

export default function RoadBar({ labels, current, goal }) {
  const names = ['출발', ...labels, goal]
  return (
    <div className="roadbar" aria-hidden="true">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none">
        <path className="wave" d="M0,38 C14,22 30,48 50,34 S86,18 100,32 L100,100 L0,100 Z" />
        <path className="road" d={roadPath()} vectorEffect="non-scaling-stroke" />
      </svg>
      {names.map((name, i) => {
        const state = i === 0 ? 'done' : i - 1 < current ? 'done' : i - 1 === current ? 'now' : 'todo'
        const isGoal = i === POINTS - 1
        return (
          <div key={name + i} className={`node ${state} ${isGoal ? 'goal' : ''}`} style={{ left: `${x(i)}%`, top: `${y(i)}%` }}>
            <i />
            <span>{name}</span>
          </div>
        )
      })}
      <img className="road-bugi" src="/pose-s.png" alt="" style={{ left: `${x(current + 1)}%`, top: `${y(current + 1)}%` }} />
    </div>
  )
}
