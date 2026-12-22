import { AwardIcon, BuildingIcon } from './icons.jsx'
import CompanyLogo from './CompanyLogo.jsx'

// 고른 기업 소개 (이름, 직무, 설명, 요구 자격증). 고르기 전에는 빈 틀
export default function CompanyHeader({ company, certificates }) {
  if (!company) {
    return (
      <div className="ja-company-head is-empty">
        <div className="ja-head-row">
          <span className="ja-logo is-empty"><BuildingIcon /></span>
          <div>
            <h2>기업별 요구 역량</h2>
            <i className="ja-skel" style={{ width: '7.5rem' }} />
          </div>
        </div>
        <i className="ja-skel" style={{ width: '30rem', marginTop: '1.5rem' }} />
        <i className="ja-skel" style={{ width: '20rem', marginTop: '0.75rem' }} />
      </div>
    )
  }
  return (
    <div className="ja-company-head">
      <div className="ja-head-row">
        <CompanyLogo company={company} />
        <div>
          <h2>{company.name}</h2>
          <p className="ja-role">{company.role}</p>
        </div>
      </div>
      <p className="ja-desc">{company.description}</p>
      {certificates.length > 0 && (
        <div className="ja-certs">
          <span className="ja-certs-label">
            <AwardIcon className="ja-certs-ico" />
            요구 자격증
          </span>
          <ul>
            {certificates.map((c) => (
              <li key={c.name} className={c.owned ? 'ja-cert is-owned' : 'ja-cert'} title={c.owned ? '보유한 자격증' : '아직 없는 자격증'}>
                {c.owned && <span className="ja-cert-check" aria-label="보유">✓</span>}
                {c.name}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
