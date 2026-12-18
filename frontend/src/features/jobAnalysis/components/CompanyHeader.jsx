import { AwardIcon, BuildingIcon } from './icons.jsx'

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
        <span className="ja-logo">{company.initial}</span>
        <div>
          <h2>{company.name}</h2>
          <p className="ja-role">{company.role}</p>
        </div>
      </div>
      <p className="ja-desc">{company.description}</p>
      {certificates.length > 0 && (
        <p className="ja-certs">
          <AwardIcon className="ja-certs-ico" />
          <span className="ja-certs-label">요구 자격증</span>
          {certificates.map((c) => (
            <span key={c.name} className={c.owned ? 'ja-cert is-owned' : 'ja-cert'} title={c.owned ? '보유한 자격증' : undefined}>
              {c.name}
              {c.owned && <span aria-label="보유"> ✓</span>}
            </span>
          ))}
        </p>
      )}
    </div>
  )
}
