const R = 50 // SVG 안 레이더 반지름 (viewBox -60~60)
const RINGS = [1, 0.75, 0.5, 0.25]
const GAP_X = 1.3333 // 육각형과 이름표 사이 (rem). 육각형 반지름 --r은 카드에 남은 높이로 정해진다 (jobAnalysis.css)
const GAP_Y = 1

const angleOf = (i, n) => -Math.PI / 2 + (i * 2 * Math.PI) / n
const point = (i, n, ratio) => [Math.cos(angleOf(i, n)) * R * ratio, Math.sin(angleOf(i, n)) * R * ratio]
const polygon = (values, n) => values.map((v, i) => point(i, n, v / 100).join(',')).join(' ')

// 이름표 위치: 오른쪽은 왼쪽 정렬, 왼쪽은 오른쪽 정렬, 위/아래는 가운데
function labelStyle(i, n) {
  const cos = Math.cos(angleOf(i, n))
  const sin = Math.sin(angleOf(i, n))
  const side = cos > 0.3 ? 'right' : cos < -0.3 ? 'left' : sin < 0 ? 'top' : 'bottom'
  const shift = { right: 'translate(0,-50%)', left: 'translate(-100%,-50%)', top: 'translate(-50%,-100%)', bottom: 'translate(-50%,0)' }[side]
  return { style: { left: `calc(50% + ${cos} * (var(--r) + ${GAP_X}rem))`, top: `calc(50% + ${sin} * (var(--r) + ${GAP_Y}rem))`, transform: shift }, side }
}

// 기업 요구 역량(최대 6개 권장)과 나의 수준 비교
export default function RadarChart({ items }) {
  const n = items.length
  return (
    <div className="ja-radar">
      <ul className="ja-radar-legend">
        <li><i className="is-mine" />나의 수준</li>
        <li><i />기업이 원하는 수준</li>
      </ul>
      <svg viewBox="-60 -60 120 120" role="img" aria-label="나의 수준과 기업이 원하는 수준 비교">
        {RINGS.map((r) => (
          <polygon key={r} className={r === 1 ? 'ja-radar-grid is-outer' : 'ja-radar-grid'} points={polygon(Array(n).fill(r * 100), n)} />
        ))}
        {items.map((it, i) => {
          const [x, y] = point(i, n, 1)
          return <line key={it.id} className="ja-radar-grid" x1="0" y1="0" x2={x} y2={y} />
        })}
        <polygon className="ja-radar-mine" points={polygon(items.map((i) => i.mine), n)} />
        <polygon className="ja-radar-req" points={polygon(items.map((i) => i.required), n)} />
      </svg>
      {items.map((it, i) => {
        const { style, side } = labelStyle(i, n)
        return (
          <div key={it.id} className={`ja-radar-label is-${side} ${it.met ? 'is-met' : 'is-short'}`} style={style}>
            <span className="ja-mark">{it.name}</span>
            <small><b>{it.mine}%</b> / {it.required}%</small>
          </div>
        )
      })}
    </div>
  )
}
