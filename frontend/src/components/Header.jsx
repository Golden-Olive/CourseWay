export default function Header({ user, onLogin, onLogout, onHome, onRoadmap }) {
  return (
    <header className="header">
      <div className="brand">
        <button className="home" onClick={onHome}>
          <img src="/logo.png" alt="" />
          한성대학교
        </button>
        <button className="project" onClick={onRoadmap}>
          Course<em>Way</em>
        </button>
      </div>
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
    </header>
  )
}
