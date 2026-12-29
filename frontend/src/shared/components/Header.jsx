import { SITE } from '../config/site.js'

export default function Header({ user, onLogin, onLogout, onHome, onRoadmap, onGuide, onSearch, onJobAnalysis, page }) {
  // 로그인 전에 사용법만 볼 때는 메뉴 없이 로고와 로그인 버튼만 보인다
  const bare = !user && page === 'guide'
  return (
    <header className="header">
      <div className="brand">
        <button className="logo" onClick={onHome} aria-label={`${SITE.name} 홈`}>
          <img src="/logo-full.png" alt={SITE.name} />
        </button>
        {!bare && (
        <nav className="main-nav" aria-label="메뉴">
          <button className={page === 'search' ? 'on' : ''} onClick={onSearch}>
            검색
          </button>
          <button className={page === 'roadmap' ? 'on' : ''} onClick={onRoadmap}>
            {SITE.feature}
          </button>
          <button className={page === 'jobAnalysis' ? 'on' : ''} onClick={onJobAnalysis}>
            직무분석
          </button>
          <button className={page === 'guide' ? 'on' : ''} onClick={onGuide}>
            사용법
          </button>
        </nav>
        )}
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
