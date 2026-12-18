// 역량 % 목록 (3D 도시를 글로도 읽을 수 있게). 기업을 고르면 요구 역량만 굵게 + 충족/부족 색 막대
export default function CompetencyList({ competencies, states, selectedId, onSelect }) {
  return (
    <ul className="ja-comp-list" aria-label="나의 직무 역량">
      {competencies.map((c) => {
        const state = states?.[c.id]?.state ?? 'base'
        const cls = ['ja-comp-row', `is-${state}`, c.id === selectedId ? 'is-selected' : ''].join(' ')
        return (
          <li key={c.id}>
            <button type="button" className={cls} onClick={() => onSelect(c.id === selectedId ? null : c.id)} aria-pressed={c.id === selectedId}>
              <span className="ja-comp-name">{c.name}</span>
              <span className="ja-comp-val">{c.level}%</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
