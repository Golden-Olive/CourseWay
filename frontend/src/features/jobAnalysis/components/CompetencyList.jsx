import { useState } from 'react'
import { ChevronIcon } from './icons.jsx'

// 역량 % 목록 (3D 도시를 글로도 읽을 수 있게). 기업을 고르면 요구 역량만 굵게 + 충족/부족 색
// 제목 줄을 눌러 접었다 펼 수 있고, compact(기업 패널이 열린 상태)에서는 막대를 뺀다
export default function CompetencyList({ competencies, states, selectedId, onSelect, compact }) {
  const [folded, setFolded] = useState(false)
  return (
    <div className={`ja-comp-list${compact ? ' is-compact' : ''}${folded ? ' is-folded' : ''}`}>
      <button type="button" className="ja-comp-head" onClick={() => setFolded(!folded)} aria-expanded={!folded}>
        나의 보유 역량
        <span>
          <small>{competencies.length}개</small>
          <ChevronIcon className="ja-comp-toggle" />
        </span>
      </button>
      <div className="ja-comp-body">
        <ul aria-label="나의 직무 역량">
          {competencies.map((c) => {
            const state = states?.[c.id]?.state ?? 'base'
            const cls = ['ja-comp-row', `is-${state}`, c.id === selectedId ? 'is-selected' : ''].join(' ')
            return (
              <li key={c.id}>
                <button type="button" className={cls} style={{ '--v': c.level }} onClick={() => onSelect(c.id === selectedId ? null : c.id)} aria-pressed={c.id === selectedId}>
                  <span className="ja-comp-name" title={c.name}>{c.name}</span>
                  <span className="ja-comp-val">{c.level}%</span>
                </button>
              </li>
            )
          })}
        </ul>
      </div>
    </div>
  )
}
