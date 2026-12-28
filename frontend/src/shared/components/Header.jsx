import { SITE } from '../config/site.js'
import NavGroup from './NavGroup.jsx'

export default function Header({ user, onLogin, onLogout, onHome, onCareerMake, onCareerList, onRoadmap, onGuide, onSearch, onJobAnalysis, page }) {
  return (
    <header className="header">
      <div className="brand">
        <button className="logo" onClick={onHome} aria-label={`${SITE.name} 홈`}>
          <img src="/logo-full.png" alt={SITE.name} />
        </button>
        <nav className="main-nav" aria-label="메뉴">
          <NavGroup
            label={SITE.career}
            onClick={onCareerMake}
            items={[
              { label: '만들기', on: page === 'careerMake', onClick: onCareerMake },
              { label: '보기', on: page === 'careerList', onClick: onCareerList },
            ]}
          />
          <button className={page === 'roadmap' ? 'on' : ''} onClick={onRoadmap}>
            {SITE.feature}
          </button>
          <button className={page === 'jobAnalysis' ? 'on' : ''} onClick={onJobAnalysis}>
            역량 분석
          </button>
          <button className={page === 'search' ? 'on' : ''} onClick={onSearch}>
            검색
          </button>
          <button className={page === 'guide' ? 'on' : ''} onClick={onGuide}>
            사용법
          </button>
        </nav>
      </div>
      <div className="head-right">
      {user ? (
        <div className="account">
          <span>
            <b>{user.name}</b> · {user.grade ?? 1}학년 {user.semester ?? 1}학기
          </span>
          <button className="link" onClick={onLogout}>
            로그아웃
          </button>
        </div>
      ) : (
        <button className="login-button" onClick={onLogin}>
          로그인
        </button>
      )}
      </div>
    </header>
  )
}
