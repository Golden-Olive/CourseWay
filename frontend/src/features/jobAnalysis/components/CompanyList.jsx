import { ChevronIcon, SortIcon } from './icons.jsx'

// 추천 기업 목록. 정렬(충족률 높은/낮은 순)을 바꿀 수 있고, 누르면 그 기업과 비교한다 (다시 누르면 해제)
export default function CompanyList({ ranked, selectedId, order, onToggleOrder, onSelect }) {
  return (
    <section className="ja-companies">
      <div className="ja-companies-head">
        <h3>추천 기업</h3>
        <button type="button" className="ja-sort" onClick={onToggleOrder}>
          <SortIcon />
          충족률 {order === 'desc' ? '높은' : '낮은'} 순
        </button>
      </div>
      <ul>
        {ranked.map(({ company: c, fulfillment }) => {
          const on = c.id === selectedId
          return (
            <li key={c.id}>
              <button type="button" className={on ? 'ja-company-row is-on' : 'ja-company-row'} onClick={() => onSelect(on ? null : c.id)} aria-pressed={on}>
                <span className="ja-logo is-sm">{c.initial}</span>
                <span className="ja-company-name">{c.name}</span>
                <span className="ja-company-role">{c.role}</span>
                <span className="ja-company-pick">
                  {c.pick && (
                    <>
                      <img src="/bugi-closed.png" alt="" />
                      부기픽
                    </>
                  )}
                </span>
                <span className="ja-company-pct">{fulfillment}%</span>
                <ChevronIcon className="ja-company-chev" />
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
