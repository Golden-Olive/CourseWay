import { useState } from 'react'
import HomeRoad from '../features/home/HomeRoad.jsx'
import { SITE } from '../shared/config/site.js'
import '../styles/mainHome.css'

// 로그인 후 새 메인페이지: 큰 문구 + 검색창 + 메뉴 줄, 오른쪽에는 길 위를 걷는 상상부기
export default function MainHomePage({ user, onCareer, onGuide, onJobAnalysis, onSearch }) {
  const [query, setQuery] = useState('')
  // 부기가 설 점: 1학년 1학기 = 1, 4학년 2학기 = 8
  const grade = Math.max(1, Math.min(4, Number(user?.grade) || 1))
  const semester = Math.max(1, Math.min(2, Number(user?.semester) || 1))
  const target = (grade - 1) * 2 + semester
  return (
    <main className="start mh">
      <div className="mh-stage">
        <section className="mh-copy">
          <h1>
            상상하는 미래까지,
            <br />
            <span className="mark">
              <em>한성이 함께</em>
            </span>{' '}
            걸어가요
          </h1>
          <form
            className="home-search"
            onSubmit={(e) => {
              e.preventDefault()
              if (query.trim()) onSearch(query.trim())
            }}
          >
            <div className="home-search-box">
              <svg className="hs-ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="길부기에게 무엇이든 물어보세요" aria-label="길부기에게 질문하기" autoComplete="off" />
              <button type="submit" aria-label="검색">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
              </button>
            </div>
          </form>
          <div className="start-actions">
            <button className="start-button" onClick={onCareer}>
              {SITE.career}
            </button>
            <button className="start-button sub" onClick={onJobAnalysis}>
              역량분석
            </button>
            <button className="start-button sub" onClick={onGuide}>
              사용법
            </button>
          </div>
        </section>
        <HomeRoad target={target} who={user?.studentId ?? 'guest'} />
      </div>
    </main>
  )
}
