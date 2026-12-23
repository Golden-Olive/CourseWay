import { ChevronIcon, SortIcon } from './icons.jsx'
import CompanyLogo from './CompanyLogo.jsx'

// 추천 기업 목록. 정렬(충족률 높은 순·낮은 순·가나다 순)을 고를 수 있고, 누르면 그 기업과 비교한다 (다시 누르면 해제)
const ORDERS = [
  { id: 'desc', label: '충족률 높은순' },
  { id: 'asc', label: '충족률 낮은순' },
  { id: 'name', label: '가나다순' },
]

export default function CompanyList({ ranked, selectedId, order, onOrder, onSelect }) {
  return (
    <section className="ja-companies">
      <div className="ja-companies-head">
        <h3>추천 기업</h3>
        <label className="ja-sort">
          <SortIcon />
          <select value={order} onChange={(e) => onOrder(e.target.value)} aria-label="정렬 기준">
            {ORDERS.map((o) => (
              <option key={o.id} value={o.id}>
                {o.label}
              </option>
            ))}
          </select>
          <ChevronIcon className="ja-sort-chev" />
        </label>
      </div>
      <ul>
        {ranked.map(({ company: c, fulfillment, pick }, index) => {
          const on = c.id === selectedId
          return (
            <li key={c.id} style={{ '--i': index }}>
              <button type="button" className={on ? 'ja-company-row is-on' : 'ja-company-row'} onClick={() => onSelect(on ? null : c.id)} aria-pressed={on}>
                <CompanyLogo company={c} small />
                <span className="ja-company-name">{c.name}</span>
                <span className="ja-company-role"><span>{c.role}</span></span>
                <span className="ja-company-pick">
                  {pick && (
                    <span>
                      <img src="/bugi-face.png" alt="" />
                      부기픽
                    </span>
                  )}
                </span>
                <span className="ja-company-pct">{fulfillment}%</span>
                <ChevronIcon className="ja-company-chev" />
                <span className="ja-company-meter" aria-hidden="true">
                  충족률 {fulfillment}%
                  <span className="ja-company-bar"><i style={{ width: `${fulfillment}%` }} /></span>
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
