import { ChevronIcon } from './icons.jsx'
import CompanyLogo from './CompanyLogo.jsx'
import SegmentBar from './SegmentBar.jsx'

const ORDERS = [
  { id: 'desc', label: '충족률 높은순' },
  { id: 'asc', label: '충족률 낮은순' },
  { id: 'name', label: '가나다순' },
]

// 추천 기업 목록. 제목은 고정하고 목록만 스크롤한다. children은 제목 줄 오른쪽 끝(닫기)에 놓인다
export default function CompanyList({ ranked, total = ranked.length, order, onOrder, onSelect, children }) {
  return (
    <>
      <header className="cr-head">
        <h2>추천 기업</h2>
        <small>{total}곳</small>
        {onOrder && (
          <label className="ja-sort">
            <select value={order} onChange={(e) => onOrder(e.target.value)} aria-label="정렬 기준">
              {ORDERS.map((o) => (
                <option key={o.id} value={o.id}>{o.label}</option>
              ))}
            </select>
            <ChevronIcon />
          </label>
        )}
        {children}
      </header>
      <ul className="ja-box ja-companies">
        {ranked.map(({ company: c, fulfillment, pick }, index) => (
          <li key={c.id} style={{ '--i': Math.min(index, 8) }}>
            <button type="button" onClick={() => onSelect?.(c.id)}>
              <CompanyLogo company={c} />
              <span className="ja-company-name">
                <b>{c.name}</b>
                {pick && <i>부기픽</i>}
                <small>{c.role}</small>
              </span>
              <SegmentBar value={fulfillment} />
              <b className="ja-pct" aria-label={`충족률 ${fulfillment}%`}>{fulfillment}%</b>
              <ChevronIcon />
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}
