import { useEffect, useState } from 'react'
import { login } from '../features/auth/authService.js'
import { SITE } from '../shared/config/site.js'
import Walker, { WALK } from '../shared/components/Walker.jsx'
import '../styles/homeLogin.css'

// 로그인 전 첫 화면: 헤더 없이 로고·제목·로그인 칸·사용법만 보인다. 로그인하면 App이 새 메인페이지로 바꾼다.
let played = false // 새로고침하기 전까지는 한 번만 재생

// 한성대학교(로고)를 눌렀을 때처럼 애니메이션을 다시 보여주고 싶을 때 쓴다
export function replayIntro() {
  played = false
}

// 다 걸어온 뒤 글자가 차례로 올라온다 (로고·제목, 로그인 칸, 사용법)
const REVEAL = [0, 0.4, 0.8].map((d) => `${WALK + d}s`)
const INTRO_END = (WALK + 0.8 + 0.7) * 1000 // 마지막 글자 애니메이션이 끝나는 시각(ms)

export default function LoginHomePage({ onLogin, onGuide }) {
  const [intro, setIntro] = useState(() => !played)
  const [studentId, setStudentId] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    played = true // 렌더 중에 바꾸면 개발 모드(StrictMode)의 두 번째 렌더에서 애니메이션이 꺼진다
  }, [])

  // 애니메이션 중에 Space를 누르면 건너뛰고 다 걸어온 화면을 바로 보여준다 (글 쓰는 칸에서는 그대로 띄어쓰기)
  useEffect(() => {
    if (!intro) return
    const onKey = (e) => {
      if (e.code !== 'Space' || e.target.closest?.('input, textarea, select, [contenteditable]')) return
      e.preventDefault()
      document.activeElement?.blur?.()
      setIntro(false)
    }
    window.addEventListener('keydown', onKey)
    const t = setTimeout(() => window.removeEventListener('keydown', onKey), INTRO_END)
    return () => {
      clearTimeout(t)
      window.removeEventListener('keydown', onKey)
    }
  }, [intro])

  async function handleSubmit(e) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setMessage('')
    try {
      const user = await login(studentId.trim(), password)
      if (user) onLogin(user)
      else setMessage('아이디 또는 비밀번호가 맞지 않아요.')
    } catch {
      setMessage('서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className={intro ? 'hl intro' : 'hl'}>
      <section className="hl-main">
        <div className="reveal" style={{ '--d': REVEAL[0] }}>
          <h1 className="hl-logo">
            <img src="/logo-full.png" alt={SITE.name} />
          </h1>
          <p className="hl-sub">
            상상하는 미래까지,
            <br />
            <span className="mark">
              <em>한성이 함께</em>
            </span>{' '}
            걸어가요
          </p>
        </div>
        <form className="hl-form reveal" style={{ '--d': REVEAL[1] }} onSubmit={handleSubmit} aria-label="로그인">
          <label className="sr-only" htmlFor="hl-id">ID</label>
          <div className="line-field">
            <input id="hl-id" autoComplete="username" placeholder="ID" value={studentId} onChange={(e) => setStudentId(e.target.value)} />
          </div>
          <label className="sr-only" htmlFor="hl-pw">PW</label>
          <div className="line-field">
            <input id="hl-pw" type={show ? 'text' : 'password'} autoComplete="current-password" placeholder="PW" value={password} onChange={(e) => setPassword(e.target.value)} />
            <button type="button" className="eye" onClick={() => setShow((v) => !v)} aria-label={show ? '비밀번호 숨기기' : '비밀번호 보기'} aria-pressed={show}>
              {show ? (
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z" /><circle cx="12" cy="12" r="3" /></svg>
              ) : (
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z" /><circle cx="12" cy="12" r="3" /><path d="M4 4l16 16" /></svg>
              )}
            </button>
            <div className="hl-msg" role="alert">{message}</div>
          </div>
          <button className="hl-submit" type="submit" disabled={busy}>
            로그인
          </button>
        </form>
        <button type="button" className="hl-guide reveal" style={{ '--d': REVEAL[2] }} onClick={onGuide}>
          사용법 확인하기
        </button>
      </section>
      <Walker />
    </main>
  )
}
