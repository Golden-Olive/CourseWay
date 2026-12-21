import { useLayoutEffect, useState } from 'react'

// 이수구분 범례에서 고른 구분(예: 1트랙 전필)에 해당하는 과목들을 학기 순서대로 잇는 '길'.
// 학기 카드 안 왼쪽 여백을 세로 길로 쓰고, 카드와 카드 사이는 위·아래 줄 사이 틈(row gap)을 지나간다.
//   stage: 학기 카드들을 감싸는 요소(.rm-stage). 카드(.sem)와 강조된 줄(li.hit)을 여기서 찾는다.
//   kind: 고른 구분 키(t1f, t2f, gp, t1o, t2o, il). 바뀌면 길을 다시 그린다.
//   deps: 이 값이 바뀌면 위치를 다시 잰다(과목 선택, 직업 등).
export default function KindPath({ stage, kind, deps }) {
  const [geo, setGeo] = useState(null)

  useLayoutEffect(() => {
    if (!stage || !kind) return setGeo(null)
    const measure = () => {
      const base = stage.getBoundingClientRect()
      const cards = [...stage.querySelectorAll('.semesters > .sem')]
      if (!cards.length) return setGeo(null)
      const rects = cards.map((c) => c.getBoundingClientRect())
      // 위 줄 카드 아래 끝과 아래 줄 카드 위 끝의 가운데 = 카드 사이를 지나는 길의 높이
      const topBottom = Math.max(...rects.slice(0, 4).map((r) => r.bottom))
      const lowTop = Math.min(...rects.slice(4).map((r) => r.top))
      const gapY = (topBottom + lowTop) / 2 - base.top
      const stops = [] // 카드별 { lane, ys:[], tagX:[] }
      cards.forEach((card, i) => {
        const hits = [...card.querySelectorAll('li.hit')]
        if (!hits.length) return
        const r = rects[i]
        const tag = hits[0].querySelector('.tgs')?.getBoundingClientRect()
        const lane = (r.left + (tag ? tag.left : r.left + 16)) / 2 - base.left
        stops.push({
          lane,
          rows: hits.map((li) => {
            const lr = li.getBoundingClientRect()
            const tr = li.querySelector('.tgs')?.getBoundingClientRect()
            return { y: lr.top + lr.height / 2 - base.top, x: (tr ? tr.left : lr.left) - base.left - 3 }
          }),
        })
      })
      if (!stops.length) return setGeo(null)
      let d = ''
      stops.forEach((st, k) => {
        const first = st.rows[0].y
        if (k === 0) d += `M${st.lane},${first}`
        else {
          const prev = stops[k - 1]
          const last = prev.rows[prev.rows.length - 1].y
          // 앞 카드의 마지막 줄 → 카드 사이 틈으로 → 다음 카드 길로 → 다음 카드의 첫 줄
          d += ` L${prev.lane},${last} L${prev.lane},${gapY} L${st.lane},${gapY} L${st.lane},${first}`
        }
        d += ` L${st.lane},${st.rows[st.rows.length - 1].y}`
      })
      const stubs = stops.flatMap((st) => st.rows.map((r) => ({ x1: st.lane, x2: r.x, y: r.y })))
      setGeo({ d, stubs, w: base.width, h: base.height })
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(stage)
    window.addEventListener('resize', measure)
    return () => {
      ro.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [stage, kind, deps])

  if (!geo) return null
  return (
    <svg className={`kind-path k-${kind}`} key={kind} width={geo.w} height={geo.h} viewBox={`0 0 ${geo.w} ${geo.h}`} aria-hidden="true">
      <path className="road" d={geo.d} pathLength="1" />
      {geo.stubs.map((s, i) => (
        <g key={i} className="stop" style={{ '--n': i }}>
          <path d={`M${s.x1},${s.y} L${s.x2},${s.y}`} />
          <circle cx={s.x1} cy={s.y} r="3.5" />
        </g>
      ))}
    </svg>
  )
}
