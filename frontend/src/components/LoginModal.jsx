import { useEffect, useState } from 'react'
import { login } from '../auth.js'

export default function LoginModal({ onLogin, onClose }) {
  const [studentId, setStudentId] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  function handleSubmit(e) {
    e.preventDefault()
    const user = login(studentId.trim(), password)
    if (user) onLogin(user)
    else setMessage('학번 또는 비밀번호가 맞지 않아요.')
  }

  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal" role="dialog" aria-modal="true" aria-labelledby="login-title" onSubmit={handleSubmit}>
        <h2 id="login-title">로그인</h2>
        <p>학번과 비밀번호를 입력해 주세요.</p>
        <label htmlFor="studentId">학번</label>
        <input id="studentId" inputMode="numeric" autoFocus placeholder="학번을 입력하세요" value={studentId} onChange={(e) => setStudentId(e.target.value)} />
        <label htmlFor="password">비밀번호</label>
        <input id="password" type="password" placeholder="비밀번호를 입력하세요" value={password} onChange={(e) => setPassword(e.target.value)} />
        <div className="message" role="alert">{message}</div>
        <button className="submit" type="submit">
          로그인
        </button>
        <button className="forgot" type="button" onClick={() => setMessage('데모 버전이에요. 테스트 계정은 users.json에 있어요.')}>
          비밀번호를 잊으셨나요?
        </button>
      </form>
    </div>
  )
}
