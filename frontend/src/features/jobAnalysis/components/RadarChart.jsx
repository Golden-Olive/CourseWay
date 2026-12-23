import { CursorIcon } from './icons.jsx'

const R = 50 // SVG 안 레이더 반지름 (viewBox -60~60)
const RINGS = [0.2, 0.4, 0.6, 0.8, 1]
const LABEL_X = 10.2 // 라벨이 놓이는 거리 (rem). 육각형(반지름 약 6.9rem) 바로 바깥
const LABEL_Y = 9.4
const LEAD = 1.14 // 꼭짓점에서 이름표 쪽으로 뻗는 선의 끝 (반지름 배수)

const angleOf = (i, n) => -Math.PI / 2 + (i * 2 * Math.PI) / n
const point = (i, n, ratio) => [Math.cos(angleOf(i, n)) * R * ratio, Math.sin(angleOf(i, n)) * R * ratio]
const polygon = (values, n) => values.map((v, i) => point(i, n, v / 100).join(',')).join(' ')

// 라벨 위치: 오른쪽은 왼쪽 정렬, 왼쪽은 오른쪽 정렬, 위/아래는 가운데
function labelStyle(i, n) {
  const a = angleOf(i, n)
  const cos = Math.cos(a)
  const sin = Math.sin(a)
  const side = cos > 0.3 ? 'right' : cos < -0.3 ? 'left' : sin < 0 ? 'top' : 'bottom'
  const shift = { right: 'translate(0,-50%)', left: 'translate(-100%,-50%)', top: 'translate(-50%,-100%)', bottom: 'translate(-50%,0)' }[side]
  return { style: { left: `calc(50% + ${cos * LABEL_X}rem)`, top: `calc(50% + ${sin * LABEL_Y}rem)`, transform: shift }, side }
}

function Grid({ n }) {
  return (
    <>
      {[...RINGS].reverse().map((r) => ( // 바깥 고리(옅은 바탕)를 먼저 그려 안쪽 고리를 덮지 않게
        <polygon key={r} className={r === 1 ? 'ja-radar-ring is-outer' : 'ja-radar-ring'} points={polygon(Array(n).fill(r * 100), n)} />
      ))}
      {Array.from({ length: n }, (_, i) => {
        const [x, y] = point(i, n, 1)
        const [lx, ly] = point(i, n, LEAD)
        return (
          <g key={i}>
            <line className="ja-radar-axis" x1="0" y1="0" x2={x} y2={y} />
            <line className="ja-radar-lead" x1={x} y1={y} x2={lx} y2={ly} />
            <circle className="ja-radar-tip" cx={lx} cy={ly} r="0.8" />
          </g>
        )
      })}
    </>
  )
}

function Legend() {
  return (
    <ul className="ja-radar-legend">
      <li><i className="is-met" /><b>충족</b>기업 기준 이상</li>
      <li><i className="is-short" /><b>부족</b>기업 기준 미만</li>
      <li className="is-split"><i className="is-mine" />나의 수준</li>
      <li><i className="is-req" />기업이 원하는 수준</li>
    </ul>
  )
}

// 기업 요구 역량(최대 6개 권장) vs 나의 수준. items가 없으면 빈 틀만 보여 준다
export default function RadarChart({ items }) {
  if (!items) {
    const n = 6
    return (
      <div className="ja-radar is-empty">
        <Legend />
        <svg className="ja-radar-svg" viewBox="-60 -60 120 120" aria-hidden="true">
          <Grid n={n} />
        </svg>
        <span className="ja-radar-center"><CursorIcon /></span>
        {Array.from({ length: n }, (_, i) => (
          <div key={i} className="ja-radar-label is-skeleton" style={labelStyle(i, n).style}>
            <i className="ja-skel" style={{ width: '5.5rem' }} />
            <i className="ja-skel" style={{ width: '4rem' }} />
          </div>
        ))}
      </div>
    )
  }

  const n = items.length
  return (
    <div className="ja-radar">
      <Legend />
      <svg className="ja-radar-svg" viewBox="-60 -60 120 120" role="img" aria-label="나의 수준과 기업이 원하는 수준 비교">
        <Grid n={n} />
        <polygon className="ja-radar-req" points={polygon(items.map((i) => i.required), n)} />
        <polygon className="ja-radar-mine" points={polygon(items.map((i) => i.mine), n)} />
        {items.map((it, i) => {
          const [x, y] = point(i, n, it.required / 100)
          return <circle key={`r${it.id}`} className="ja-radar-dot is-req" cx={x} cy={y} r="1.1" />
        })}
        {items.map((it, i) => {
          const [x, y] = point(i, n, it.mine / 100)
          return <circle key={`m${it.id}`} className="ja-radar-dot is-mine" cx={x} cy={y} r="1.4" />
        })}
      </svg>
      {items.map((it, i) => {
        const { style, side } = labelStyle(i, n)
        return (
          <div key={it.id} className={`ja-radar-label is-${side} ${it.met ? 'is-met' : 'is-short'}`} style={style}>
            <div className="ja-radar-name">
              {it.name}
              {it.common && <span className="ja-badge-common">공통</span>}
            </div>
            <div className="ja-radar-val">
              나 <b>{it.mine}%</b> <span>/</span> <b className="is-req">{it.required}%</b>
            </div>
          </div>
        )
      })}
    </div>
  )
}
