import SegmentBar from './SegmentBar.jsx'

// 보유 역량 목록 (3D 도시를 글로도 읽을 수 있게). 누르면 도시에서 그 건물이 강조된다
export default function CompetencyList({ competencies, selectedId, onSelect }) {
  return (
    <>
      <header className="cr-head">
        <h2>보유 역량</h2>
        <small>{competencies.length}개</small>
      </header>
      <ul className="ja-box ja-skills" aria-label="나의 직무 역량">
        {competencies.map((c) => (
          <li key={c.id}>
            <button type="button" className={c.id === selectedId ? 'is-selected' : undefined} onClick={() => onSelect?.(c.id === selectedId ? null : c.id)} aria-pressed={c.id === selectedId}>
              {/* 이름이 길면 '엔지니어링' 앞에서 줄을 바꾼다 */}
              <span title={c.name}>{c.name.replace(/엔지니어링$/, '\u200b엔지니어링')}</span>
              <SegmentBar value={c.level} />
              <b>{c.level}%</b>
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}
