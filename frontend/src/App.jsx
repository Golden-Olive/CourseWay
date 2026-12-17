import { useState } from 'react'
import { currentUser, logout } from './auth.js'
import Header from './components/Header.jsx'
import StartPage, { replayIntro } from './components/StartPage.jsx'
import StartChoice from './components/StartChoice.jsx'
import LoginModal from './components/LoginModal.jsx'
import RoadmapPage from './components/RoadmapPage.jsx'
import GuidePage from './components/GuidePage.jsx'
import Footer from './components/Footer.jsx'

export default function App() {
  const [user, setUser] = useState(currentUser)
  // 새로고침해도 보던 화면(상상로드/사용법)이 유지되도록 sessionStorage에 기억한다 (로그인 여부와 무관)
  const [page, setPageState] = useState(() => {
    const saved = sessionStorage.getItem('courseway.page')
    return saved === 'roadmap' || saved === 'guide' ? saved : 'start'
  })
  const setPage = (next) => {
    setPageState(next)
    sessionStorage.setItem('courseway.page', next)
  }
  // 같은 화면에서 다시 눌러도 처음부터 보이도록 key를 올린다
  const [startKey, setStartKey] = useState(0)
  const [roadKey, setRoadKey] = useState(0)
  // null: 닫힘, 'header': 로그인 버튼, 'start': 상상로드 시작하기
  const [loginFrom, setLoginFrom] = useState(null)
  const [choosing, setChoosing] = useState(false)

  // 로그인한 상태면 바로 시작, 아니면 로그인/비로그인 선택창을 띄운다 (비로그인: 선택 내용은 저장하지 않는다)
  function handleStart() {
    if (user) setPage('roadmap')
    else setChoosing(true)
  }

  function startGuest() {
    setChoosing(false)
    setPage('roadmap')
  }

  function startLogin() {
    setChoosing(false)
    setLoginFrom('start')
  }

  function handleHome() {
    replayIntro()
    setStartKey((k) => k + 1)
    setPage('start')
  }

  function handleGuide() {
    setPage('guide')
  }

  function handleRoadmap() {
    if (user || page !== 'roadmap') setRoadKey((k) => k + 1)
    setPage('roadmap')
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
      <Header user={user} onLogin={() => setLoginFrom('header')} onLogout={handleLogout} onHome={handleHome} onRoadmap={handleRoadmap} onGuide={handleGuide} page={page} />
      {page === 'roadmap' ? (
        <RoadmapPage key={`${user?.studentId ?? 'guest'}-${roadKey}`} user={user} />
      ) : (
        <>
          {page === 'guide' ? <GuidePage /> : <StartPage key={startKey} onStart={handleStart} onGuide={handleGuide} />}
          <Footer onGuide={handleGuide} page={page} />
        </>
      )}
      {choosing && <StartChoice onLogin={startLogin} onGuest={startGuest} onClose={() => setChoosing(false)} />}
      {loginFrom && <LoginModal onLogin={handleLogin} onClose={() => setLoginFrom(null)} />}
    </>
  )
}
