import { useState } from 'react'
import { currentUser, logout } from './auth.js'
import Header from './components/Header.jsx'
import StartPage from './components/StartPage.jsx'
import LoginModal from './components/LoginModal.jsx'
import RoadmapPage from './components/RoadmapPage.jsx'

export default function App() {
  const [user, setUser] = useState(currentUser)
  const [page, setPage] = useState('start')
  // null: 닫힘, 'header': 로그인 버튼, 'start': 로드맵 시작하기
  const [loginFrom, setLoginFrom] = useState(null)

  function handleStart() {
    if (user) setPage('roadmap')
    else setLoginFrom('start')
  }

  function handleLogin(found) {
    setUser(found)
    if (loginFrom === 'start') setPage('roadmap')
    setLoginFrom(null)
  }

  function handleLogout() {
    logout()
    setUser(null)
    setPage('start')
  }

  return (
    <>
      <Header user={user} onLogin={() => setLoginFrom('header')} onLogout={handleLogout} onHome={() => setPage('start')} />
      {page === 'roadmap' && user ? <RoadmapPage key={user.studentId} user={user} /> : <StartPage onStart={handleStart} />}
      {loginFrom && <LoginModal onLogin={handleLogin} onClose={() => setLoginFrom(null)} />}
    </>
  )
}
