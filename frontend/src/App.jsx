import { useState } from 'react'
import { currentUser, logout } from './auth.js'
import Header from './components/Header.jsx'
import StartPage, { replayIntro } from './components/StartPage.jsx'
import LoginModal from './components/LoginModal.jsx'
import RoadmapPage from './components/RoadmapPage.jsx'

export default function App() {
  const [user, setUser] = useState(currentUser)
  // 새로고침해도 보던 화면이 유지되도록 sessionStorage에 기억한다 (로그인한 경우만)
  const [page, setPageState] = useState(() => (currentUser() && sessionStorage.getItem('courseway.page') === 'roadmap' ? 'roadmap' : 'start'))
  const setPage = (next) => {
    setPageState(next)
    sessionStorage.setItem('courseway.page', next)
  }
  // 같은 화면에서 다시 눌러도 처음부터 보이도록 key를 올린다
  const [startKey, setStartKey] = useState(0)
  const [roadKey, setRoadKey] = useState(0)
  // null: 닫힘, 'header': 로그인 버튼, 'start': 로드맵 시작하기
  const [loginFrom, setLoginFrom] = useState(null)

  function handleStart() {
    if (user) setPage('roadmap')
    else setLoginFrom('start')
  }

  function handleHome() {
    replayIntro()
    setStartKey((k) => k + 1)
    setPage('start')
  }

  function handleRoadmap() {
    if (user) {
      setRoadKey((k) => k + 1)
      setPage('roadmap')
    } else setLoginFrom('start')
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
      <Header user={user} onLogin={() => setLoginFrom('header')} onLogout={handleLogout} onHome={handleHome} onRoadmap={handleRoadmap} />
      {page === 'roadmap' && user ? <RoadmapPage key={`${user.studentId}-${roadKey}`} user={user} /> : <StartPage key={startKey} onStart={handleStart} />}
      {loginFrom && <LoginModal onLogin={handleLogin} onClose={() => setLoginFrom(null)} />}
    </>
  )
}
