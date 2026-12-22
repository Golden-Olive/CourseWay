import { BuildingIcon } from './icons.jsx'
import { logoTone } from './logoTone.js'

// 기업 로고 배지: 기업 색 옅은 사각 안에 빌딩 아이콘 + 오른쪽 아래 진한 회색 첫 글자 딱지
export default function CompanyLogo({ company, small = false }) {
  return (
    <span className={small ? 'ja-logo is-sm' : 'ja-logo'} style={{ '--tone': logoTone(company.name) }}>
      <BuildingIcon className="ja-logo-ico" />
      <span className="ja-logo-initial">{company.initial}</span>
    </span>
  )
}
