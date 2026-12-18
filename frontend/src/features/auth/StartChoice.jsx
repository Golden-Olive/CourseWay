import { useEffect } from 'react'

export default function StartChoice({ onLogin, onGuest, onClose }) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal choice" role="dialog" aria-modal="true" aria-labelledby="choice-title">
        <h2 id="choice-title">어떻게 시작할까요?</h2>
        <p>로그인하지 않아도 상상로드를 만들 수 있어요.</p>
        <div className="choice-list">
          <button className="choice-card main" onClick={onLogin}>
            <b>
              로그인하고 시작하기 <span className="choice-tag">추천</span>
            </b>
            <ul>
              <li>이미 들은 학기는 자동으로 반영돼요</li>
              <li>남은 학기만 골라서 더 간단해요</li>
              <li>고른 과목이 저장돼서 언제든 이어서 볼 수 있어요</li>
            </ul>
          </button>
          <button className="choice-card" onClick={onGuest}>
            <b>로그인 없이 사용하기</b>
            <ul>
              <li>1-1부터 4-2까지 직접 골라 볼 수 있어요</li>
              <li>
                자동 저장되지 않으니 마지막에
                <br />
                이미지로 저장해 주세요
              </li>
            </ul>
          </button>
        </div>
      </div>
    </div>
  )
}
