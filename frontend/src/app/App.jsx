import { useState } from 'react'
import { currentUser, logout } from '../features/auth/authService.js'
import Header from '../shared/components/Header.jsx'
import StartPage, { replayIntro } from '../pages/StartPage.jsx'
import StartChoice from '../features/auth/StartChoice.jsx'
import LoginModal from '../features/auth/LoginModal.jsx'
import RoadmapPage from '../pages/RoadmapPage.jsx'
import GuidePage from '../pages/GuidePage.jsx'
import Footer from '../shared/components/Footer.jsx'
import SearchPage from '../pages/SearchPage.jsx'
import { SAMPLE_RECENT } from '../features/search/searchService.js'

export default function App() {
  const [user, setUser] = useState(currentUser)
  // 새로고침해도 보던 화면(상상로드/사용법)이 유지되도록 sessionStorage에 기억한다 (로그인 여부와 무관)
  const [page, setPageState] = useState(() => {
    const saved = sessionStorage.getItem('courseway.page')
    return saved === 'roadmap' || saved === 'guide' || saved === 'search' ? saved : 'start'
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
  // 검색: 홈에서 넘어온 첫 질문(seed)과 최근 질문 목록. 헤더 '검색'을 누르면 시작 화면부터 다시 연다
  const [search, setSearch] = useState({ key: 0, seed: null })
  const [recent, setRecent] = useState(SAMPLE_RECENT)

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

  function openSearch(seed = null) {
    setSearch((s) => ({ key: s.key + 1, seed }))
    setPage('search')
  }

  function handleAsked(q) {
    setRecent((list) => [{ group: '오늘', question: q }, ...list.filter((r) => r.question !== q)])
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
      <Header user={user} onLogin={() => setLoginFrom('header')} onLogout={handleLogout} onHome={handleHome} onRoadmap={handleRoadmap} onGuide={handleGuide} onSearch={() => openSearch()} page={page} />
      {page === 'search' ? (
        <SearchPage key={search.key} user={user} seed={search.seed} recent={recent} onAsked={handleAsked} onRoadmap={handleRoadmap} />
      ) : page === 'roadmap' ? (
        <RoadmapPage key={`${user?.studentId ?? 'guest'}-${roadKey}`} user={user} />
      ) : (
        <>
          {page === 'guide' ? <GuidePage /> : <StartPage key={startKey} onStart={handleStart} onGuide={handleGuide} onSearch={openSearch} />}
          {page === 'guide' && <Footer onGuide={handleGuide} onSearch={() => openSearch()} page={page} />}
        </>
      )}
      {choosing && <StartChoice onLogin={startLogin} onGuest={startGuest} onClose={() => setChoosing(false)} />}
      {loginFrom && <LoginModal onLogin={handleLogin} onClose={() => setLoginFrom(null)} />}
    </>
  )
}
