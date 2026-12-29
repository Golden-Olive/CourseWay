import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { currentUser, logout } from '../features/auth/authService.js'
import { keepSession } from '../features/auth/sessionKeeper.js'
import { AUTH_EXPIRED_EVENT } from '../shared/api/session.js'
import Header from '../shared/components/Header.jsx'
import LoginHomePage, { replayIntro } from '../pages/LoginHomePage.jsx'
import MainHomePage from '../pages/MainHomePage.jsx'
import StartFlow from '../features/roadmap/components/start/StartFlow.jsx'
import LoginModal from '../features/auth/LoginModal.jsx'
import { loadPlan } from '../features/roadmap/planStore.js'
import { initNav, onNav, pushNav } from './navHistory.js'
import RoadmapPage from '../pages/RoadmapPage.jsx'
import GuidePage from '../pages/GuidePage.jsx'
import RoadmapTour from '../features/tutorial/RoadmapTour.jsx'
import Footer from '../shared/components/Footer.jsx'
import SearchPage from '../pages/SearchPage.jsx'
import { SAMPLE_CONVERSATIONS } from '../features/search/searchService.js'

// 직무분석은 three.js(3D)를 쓰므로 그 탭을 열 때만 따로 불러온다 (다른 화면 첫 로딩에 영향 없음)
const JobAnalysisPage = lazy(() => import('../pages/JobAnalysisPage.jsx'))

export default function App() {
  const [user, setUser] = useState(currentUser)
  // 새로고침해도 보던 화면(상상로드/사용법)이 유지되도록 sessionStorage에 기억한다 (로그인 여부와 무관)
  const [page, setPageState] = useState(() => {
    const saved = sessionStorage.getItem('courseway.page')
    return ['roadmap', 'guide', 'search', 'jobAnalysis'].includes(saved) ? saved : 'start'
  })
  const setPage = (next) => {
    setPageState(next)
    if (next !== 'roadmap') setStarting(false) // 시작 모달이 떠 있을 때 헤더로 다른 화면에 가면 모달도 닫는다
    sessionStorage.setItem('courseway.page', next)
    pushNav({ page: next, detail: null, chat: null }) // 뒤로가기로 이 화면에 돌아올 수 있게 기록을 쌓는다
  }

  // 브라우저 뒤로·앞으로: 기록에 적힌 화면으로 되돌린다 (기록을 또 쌓지 않도록 setPage를 쓰지 않는다)
  useEffect(() => {
    initNav({ page })
    return onNav((view) => {
      const next = view.page ?? 'start'
      setPageState(next)
      setLoginOpen(false) // 뒤로·앞으로 이동하면 떠 있던 로그인 창은 닫는다
      pendingRef.current = null
      if (next !== 'roadmap') setStarting(false)
      sessionStorage.setItem('courseway.page', next)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  // 같은 화면에서 다시 눌러도 처음부터 보이도록 key를 올린다
  const [startKey, setStartKey] = useState(0)
  const [roadKey, setRoadKey] = useState(0)
  const [loginOpen, setLoginOpen] = useState(false)
  const [tour, setTour] = useState(0) // 튜토리얼 다시 보기 요청 횟수 (0이면 처음 한 번만 자동으로 뜬다)
  const [starting, setStarting] = useState(false) // 상상로드 시작 모달
  const [picked, setPicked] = useState(null) // 시작 모달에서 고른 { jobId, set, data }. 바로 이어서 여는 로드맵에만 쓴다
  // 검색: 홈에서 넘어온 첫 질문(seed)과 최근 대화 목록(대화 단위). 헤더 '검색'을 누르면 시작 화면부터 다시 연다
  const [search, setSearch] = useState({ key: 0, seed: null })
  const [conversations, setConversations] = useState(SAMPLE_CONVERSATIONS)

  // 홈의 '상상로드 시작하기'와 헤더의 '상상로드': 상상로드 화면으로 먼저 넘어가고, 그 위에 시작 모달을 띄운다
  function handleStart() {
    handleRoadmap()
    setStarting(true)
  }

  // 볼 수 있는 로드맵이 이미 있을 때만 모달을 닫을 수 있다(바깥 클릭·Esc). 없으면 골라야 한다
  const canClose = !!(picked?.jobId ?? (user && loadPlan(user.studentId).jobId))

  // 로그인 토큰이 만료되면(서버 401) 로그아웃 상태로 바꾸고 로그인 창을 다시 띄운다
  useEffect(() => {
    const onExpired = () => {
      setUser(null)
      setLoginOpen(true)
    }
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired)
  }, [])

  // 로그인한 동안: 쓰고 있으면 토큰을 새로 받고, 오래 조작이 없으면 위의 만료 처리로 로그아웃한다
  useEffect(() => {
    if (user) return keepSession()
  }, [user?.studentId]) // eslint-disable-line react-hooks/exhaustive-deps

  // 직무분석은 로그인해야 볼 수 있다. 화면은 넘어가고(내용은 흐리게 가림) 그 위에 로그인 창을 띄운다
  function handleJobAnalysis() {
    setPage('jobAnalysis')
    if (!user) setLoginOpen(true)
  }

  // 새로고침·뒤로가기로 로그인 없이 직무분석에 들어온 경우에도 로그인 창을 띄운다
  useEffect(() => {
    if (page === 'jobAnalysis' && !user) setLoginOpen(true)
  }, [page, user])

  function finishStart(choice) {
    setStarting(false)
    setPicked(choice)
    setRoadKey((k) => k + 1) // 뒤에 떠 있던 상상로드를 고른 직업·트랙으로 다시 연다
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

  // 검색 카드의 '상상로드에서 전체 보기': 카드의 직업을 고른 상태로 상상로드를 연다
  // - 트랙 세트는 정하지 않음 → 상상로드가 1위 세트로 열고, 같은 직업을 이미 보고 있었으면 그 계획을 그대로 둔다
  // - 로드맵이 아직 없으면 상상로드 화면이 분석·로드맵 만들기를 이어서 한다 (서버가 같은 작업은 한 번만 함)
  function openRoadmapFor(job) {
    if (!job?.code) return handleRoadmap()
    setStarting(false)
    setPicked({ jobId: job.code, set: null })
    setRoadKey((k) => k + 1)
    setPage('roadmap')
  }

  function handleGuide() {
    setPage('guide')
  }

  // 헤더 '상상로드'로 돌아올 때는 시작 모달을 띄우지 않는다. 로그인 상태면 저장된 로드맵을 다시 읽고,
  // 비로그인은 고른 직업·트랙(picked)을 기억해 두어 다른 화면에 갔다 와도 그대로 보인다
  function handleRoadmap() {
    setRoadKey((k) => k + 1)
    if (user) setPicked(null)
    setPage('roadmap')
  }

  function handleLogin(found) {
    setPicked(null) // 로그인 전에 고른 직업이 저장된 로드맵을 덮어쓰지 않도록 비운다
    setUser(found)
    setStarting(false) // 저장된 로드맵이 있으면 바로 보여 준다. 없으면 상상로드가 다시 띄운다
    setLoginOpen(false)
    // 사용법의 바로가기 버튼을 눌러 로그인했다면, 누른 버튼의 화면으로 바로 보낸다
    const run = pendingRef.current
    pendingRef.current = null
    if (run) run()
  }

  // 사용법의 바로가기 버튼: 로그인했으면 바로 이동, 아니면 로그인 창을 띄우고 로그인하면 그 화면으로 이동
  const pendingRef = useRef(null)
  const needLogin = (run) => () => {
    if (user) return run()
    pendingRef.current = run
    setLoginOpen(true)
  }
  const closeLogin = () => {
    pendingRef.current = null
    setLoginOpen(false)
  }

  function handleLogout() {
    logout()
    setUser(null)
    setPage('start')
  }

  // 첫 화면: 로그인 전에는 헤더 없는 로그인 화면, 로그인하면 새 메인페이지
  const loginHome = page === 'start' && !user

  return (
    <>
      {!loginHome && <Header user={user} onLogin={() => setLoginOpen(true)} onLogout={handleLogout} onHome={handleHome} onRoadmap={handleRoadmap} onGuide={handleGuide} onSearch={() => openSearch()} onJobAnalysis={handleJobAnalysis} page={page} />}
      {page === 'jobAnalysis' ? (
        <Suspense fallback={null}>
          {user ? (
            <JobAnalysisPage key={user.studentId} user={user} />
          ) : (
            // 로그인 전: 예시 화면을 흐리게 깔고 누를 수 없게 한다(inert)
            <div className="ja-locked">
              <div className="ja-locked-preview" inert="" aria-hidden="true">
                <JobAnalysisPage key="guest" user={null} />
              </div>
              <button type="button" className="ja-locked-btn" onClick={() => setLoginOpen(true)}>로그인하고 직무분석 보기</button>
            </div>
          )}
        </Suspense>
      ) : page === 'search' ? (
        <SearchPage key={search.key} user={user} seed={search.seed} conversations={conversations} setConversations={setConversations} onRoadmap={openRoadmapFor} />
      ) : page === 'roadmap' ? (
        <RoadmapPage key={`${user?.studentId ?? 'guest'}-${roadKey}`} user={user} picked={picked} starting={starting} onNeedStart={() => setStarting(true)} />
      ) : (
        <>
          {page === 'guide' ? <GuidePage user={user} onLogin={() => setLoginOpen(true)} onRoadmap={needLogin(handleRoadmap)} onSearch={needLogin(() => openSearch())} onJobAnalysis={needLogin(() => setPage('jobAnalysis'))} /> : (user ? <MainHomePage key={startKey} user={user} onStart={handleStart} onGuide={handleGuide} onJobAnalysis={handleJobAnalysis} onSearch={openSearch} /> : <LoginHomePage key={startKey} onLogin={handleLogin} onGuide={handleGuide} />)}
          {page === 'guide' && <Footer onGuide={handleGuide} onSearch={() => openSearch()} page={page} />}
        </>
      )}
      {page === 'roadmap' && <RoadmapTour key={tour} force={tour > 0} />}
      {starting && <StartFlow onDone={finishStart} onClose={canClose && !loginOpen ? () => setStarting(false) : undefined} />}
      {loginOpen && !loginHome && <LoginModal onLogin={handleLogin} onClose={closeLogin} />}
    </>
  )
}
