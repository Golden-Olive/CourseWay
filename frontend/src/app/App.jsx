import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { currentUser, logout } from '../features/auth/authService.js'
import { keepSession } from '../features/auth/sessionKeeper.js'
import { AUTH_EXPIRED_EVENT } from '../shared/api/session.js'
import Header from '../shared/components/Header.jsx'
import LoginHomePage, { replayIntro } from '../pages/LoginHomePage.jsx'
import MainHomePage from '../pages/MainHomePage.jsx'
import LoginModal from '../features/auth/LoginModal.jsx'
import { clearView, lastView, openWithJob } from '../features/career/careerStore.js'
import { initNav, onNav, pushNav } from './navHistory.js'
import CareerRoadmapPage from '../pages/CareerRoadmapPage.jsx'
import GuidePage from '../pages/GuidePage.jsx'
import Footer from '../shared/components/Footer.jsx'
import { HEADER_HIDDEN_PAGES } from '../shared/config/site.js'
import SearchPage from '../pages/SearchPage.jsx'

// 역량분석은 three.js(3D)를 쓰므로 그 탭을 열 때만 따로 불러온다 (다른 화면 첫 로딩에 영향 없음)
const JobAnalysisPage = lazy(() => import('../pages/JobAnalysisPage.jsx'))

// 열 수 있는 화면. 상상로드('roadmap', pages/RoadmapPage.jsx)는 진로로드맵으로 바꿔 더는 열지 않는다(파일만 남겨 둠)
const PAGES = ['start', 'careerMake', 'careerList', 'guide', 'search', 'jobAnalysis']
// 새로고침·뒤로가기 기록에 남아 있는 상상로드는 진로로드맵으로 연다
const pageOf = (saved) => (saved === 'roadmap' ? 'careerMake' : PAGES.includes(saved) ? saved : 'start')

export default function App() {
  const [user, setUser] = useState(currentUser)
  // 새로고침해도 보던 화면이 유지되도록 sessionStorage에 기억한다 (로그인 여부와 무관)
  const [page, setPageState] = useState(() => pageOf(sessionStorage.getItem('courseway.page')))
  const setPage = (next) => {
    setPageState(next)
    sessionStorage.setItem('courseway.page', next)
    pushNav({ page: next, detail: null, chat: null }) // 뒤로가기로 이 화면에 돌아올 수 있게 기록을 쌓는다
  }

  // 브라우저 뒤로·앞으로: 기록에 적힌 화면으로 되돌린다 (기록을 또 쌓지 않도록 setPage를 쓰지 않는다)
  useEffect(() => {
    initNav({ page })
    return onNav((view) => {
      const next = pageOf(view.page)
      setPageState(next)
      setLoginOpen(false) // 뒤로·앞으로 이동하면 떠 있던 로그인 창은 닫는다
      pendingRef.current = null
      sessionStorage.setItem('courseway.page', next)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  // 같은 화면에서 다시 눌러도 처음부터 보이도록 key를 올린다
  const [startKey, setStartKey] = useState(0)
  const [loginOpen, setLoginOpen] = useState(false)
  // 검색: 홈에서 넘어온 첫 질문(seed)과 나눈 대화들. 헤더 '검색'을 누르면 시작 화면부터 다시 연다
  // 대화는 목록으로 보여 주지 않고, 다른 화면에 갔다가 뒤로 왔을 때 이어 보여 주는 데만 쓴다 (새로고침·로그아웃하면 사라진다)
  const [search, setSearch] = useState({ key: 0, seed: null })
  const [conversations, setConversations] = useState([])

  // 로그인 토큰이 만료되면(서버 401) 로그아웃 상태로 바꾸고 로그인 창을 다시 띄운다
  useEffect(() => {
    const onExpired = () => {
      setUser(null)
      setConversations([])
      setLoginOpen(true)
    }
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired)
  }, [])

  // 로그인한 동안: 쓰고 있으면 토큰을 새로 받고, 오래 조작이 없으면 위의 만료 처리로 로그아웃한다
  useEffect(() => {
    if (user) return keepSession()
  }, [user?.studentId]) // eslint-disable-line react-hooks/exhaustive-deps

  // 역량분석은 로그인해야 볼 수 있다. 화면은 넘어가고(내용은 흐리게 가림) 그 위에 로그인 창을 띄운다
  function handleJobAnalysis() {
    setPage('jobAnalysis')
    if (!user) setLoginOpen(true)
  }

  // 새로고침·뒤로가기로 로그인 없이 역량분석에 들어온 경우에도 로그인 창을 띄운다
  useEffect(() => {
    if (page === 'jobAnalysis' && !user) setLoginOpen(true)
  }, [page, user])

  function handleHome() {
    replayIntro()
    setStartKey((k) => k + 1)
    setPage('start')
  }

  function openSearch(seed = null) {
    setSearch((s) => ({ key: s.key + 1, seed }))
    setPage('search')
  }

  // 검색 카드의 '진로로드맵에서 전체 보기': 카드의 직업을 고른 상태로 진로로드맵을 연다 (트랙 조합은 추천 1위)
  function openCareerFor(job) {
    if (job?.code) openWithJob(job.code)
    setPage('careerMake')
  }

  // 메뉴 '진로로드맵'·홈·사용법에서 들어올 때: 만들기와 보기 중 마지막에 보던 쪽을 연다 (고른 것은 CareerRoadmapPage가 되살린다)
  const openCareer = () => setPage(lastView() === 'list' ? 'careerList' : 'careerMake')

  function handleGuide() {
    setPage('guide')
  }

  function handleLogin(found) {
    setUser(found)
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
    clearView() // 진로로드맵에서 고르던 것이 다음에 로그인한 사람에게 이어지지 않게 한다
    setConversations([])
    setUser(null)
    setPage('start')
  }

  // 첫 화면: 로그인 전에는 헤더 없는 로그인 화면, 로그인하면 새 메인페이지
  const loginHome = page === 'start' && !user

  return (
    <>
      {!loginHome && !HEADER_HIDDEN_PAGES.includes(page) && <Header user={user} onLogin={() => setLoginOpen(true)} onLogout={handleLogout} onHome={handleHome} onCareer={openCareer} onCareerMake={() => setPage('careerMake')} onCareerList={() => setPage('careerList')} onGuide={handleGuide} onSearch={() => openSearch()} onJobAnalysis={handleJobAnalysis} page={page} />}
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
              <button type="button" className="ja-locked-btn" onClick={() => setLoginOpen(true)}>로그인하고 역량분석 보기</button>
            </div>
          )}
        </Suspense>
      ) : page === 'search' ? (
        <SearchPage key={search.key} user={user} seed={search.seed} conversations={conversations} setConversations={setConversations} onRoadmap={openCareerFor} />
      ) : page === 'careerMake' || page === 'careerList' ? (
        <>
          <CareerRoadmapPage key={user?.studentId ?? 'guest'} user={user} view={page === 'careerList' ? 'list' : 'make'} onView={(view) => setPage(view === 'list' ? 'careerList' : 'careerMake')} />
          <Footer />
        </>
      ) : page === 'guide' ? (
        <GuidePage user={user} onLogin={() => setLoginOpen(true)} onCareer={needLogin(openCareer)} onSearch={needLogin(() => openSearch())} onJobAnalysis={needLogin(() => setPage('jobAnalysis'))} />
      ) : user ? (
        <MainHomePage key={startKey} user={user} onCareer={openCareer} onGuide={handleGuide} onJobAnalysis={handleJobAnalysis} onSearch={openSearch} />
      ) : (
        <LoginHomePage key={startKey} onLogin={handleLogin} onGuide={handleGuide} />
      )}
      {loginOpen && !loginHome && <LoginModal onLogin={handleLogin} onClose={closeLogin} />}
    </>
  )
}
