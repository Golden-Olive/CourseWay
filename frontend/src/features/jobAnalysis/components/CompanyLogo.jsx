import { logoOf } from '../companyLogos.js'

// 기업 로고: 둥근 사각 안에 실제 로고. 로고 파일이 없으면 같은 틀에 기업 첫 글자
export default function CompanyLogo({ company }) {
  const src = logoOf(company.name)
  return (
    <span className="ja-logo">
      {src ? <img src={src} alt="" /> : <span className="ja-logo-initial" aria-hidden="true">{company.initial}</span>}
    </span>
  )
}
