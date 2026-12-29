import { josa } from '../analysis.js'
import CompanyLogo from './CompanyLogo.jsx'
import RadarChart from './RadarChart.jsx'
import SegmentBar from './SegmentBar.jsx'

// 고른 기업과 비교: 소개 / 종합 충족률 / 요구 역량 / 요구 자격증. children은 제목 줄 오른쪽(목록으로·닫기)에 놓인다
export default function CompanyDetail({ company, comparison, certificates, children }) {
  const { items, total, fulfillment, biggestGap } = comparison
  return (
    <>
      <header className="cr-head">
        <h2>{company.name}</h2>
        <small>{company.role}</small>
        {children}
      </header>
      <div className="ja-box ja-detail">
        <div className="ja-intro">
          <CompanyLogo company={company} />
          <p>{company.description}</p>
        </div>
        <div className="ja-fulfill" tabIndex={0} aria-describedby="ja-fulfill-help">
          <h3>종합 충족률</h3>
          <SegmentBar value={fulfillment} />
          <b className="ja-pct">{fulfillment}%</b>
          <p id="ja-fulfill-help" role="tooltip">기업이 요구하는 수준을 모두 더했을 때, 내 역량으로 채운 비율이에요.</p>
        </div>
        <div className="ja-needs">
          <h3>요구 역량 <small>{total}개</small></h3>
          <RadarChart items={items} />
          <p>
            {biggestGap ? (
              <><b>{biggestGap.name}</b>{josa(biggestGap.name, '이', '가')} 가장 부족해요. {company.advice}</>
            ) : (
              '요구 역량을 모두 갖췄어요. 지금처럼 꾸준히 쌓아 가요.'
            )}
          </p>
        </div>
        {certificates.length > 0 && (
          <div>
            <h3>요구 자격증 <small>{certificates.length}개 중 {certificates.filter((c) => c.owned).length}개 보유</small></h3>
            <ul className="ja-certs">
              {certificates.map((c) => (
                <li key={c.name} className={c.owned ? 'is-owned' : undefined}>
                  <span>{c.name}</span>
                  {c.owned && <b>보유</b>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </>
  )
}
