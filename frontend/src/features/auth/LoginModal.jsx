import { useEffect, useState } from 'react'
import { login } from './authService.js'
import { SITE } from '../../shared/config/site.js'

export default function LoginModal({ onLogin, onClose }) {
  const [studentId, setStudentId] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  async function handleSubmit(e) {
    e.preventDefault()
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
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal login" role="dialog" aria-modal="true" aria-label="로그인" onSubmit={handleSubmit}>
        <img className="login-logo" src="/logo-full.png" alt={SITE.name} />
        <label className="sr-only" htmlFor="studentId">사용자 아이디</label>
        <div className="line-field">
          <input id="studentId" autoFocus autoComplete="username" placeholder="사용자 아이디" value={studentId} onChange={(e) => setStudentId(e.target.value)} />
        </div>
        <label className="sr-only" htmlFor="password">비밀번호</label>
        <div className="line-field">
          <input id="password" type={show ? 'text' : 'password'} autoComplete="current-password" placeholder="비밀번호" value={password} onChange={(e) => setPassword(e.target.value)} />
          <button type="button" className="eye" onClick={() => setShow((v) => !v)} aria-label={show ? '비밀번호 숨기기' : '비밀번호 보기'} aria-pressed={show}>
            {show ? (
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z" /><circle cx="12" cy="12" r="3" /></svg>
            ) : (
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z" /><circle cx="12" cy="12" r="3" /><path d="M4 4l16 16" /></svg>
            )}
          </button>
        </div>
        <div className="message" role="alert">{message}</div>
        <button className="submit" type="submit" disabled={busy}>
          로그인
        </button>
      </form>
    </div>
  )
}
