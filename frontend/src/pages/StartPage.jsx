import { useEffect, useState } from 'react'

let played = false // 새로고침하기 전까지는 한 번만 재생

// 한성대학교를 눌렀을 때처럼 애니메이션을 다시 보여주고 싶을 때 쓴다
export function replayIntro() {
  played = false
}

// 한 걸음이 시작될 때 발이 땅에 닿고 발자국이 찍힌다.
// x, y, w는 부기 그림 기준 %, s는 그 시점에 부기가 아직 남은 걸음 수, t는 찍히는 시각
const FOOTPRINTS = [
  { k: 1, x: 45, y: 95.2, w: 18, s: 4, t: 0.0 },
  { k: 2, x: 45, y: 97, w: 18, s: 3, t: 0.65 },
  { k: 3, x: 45, y: 95.2, w: 18, s: 2, t: 1.3 },
  { k: 4, x: 45, y: 97, w: 18, s: 1, t: 1.95 },
]

export default function StartPage({ onStart, onGuide, onSearch }) {
  const [query, setQuery] = useState('')
  const [intro] = useState(() => !played)
  useEffect(() => {
    played = true // 렌더 중에 바꾸면 개발 모드(StrictMode)의 두 번째 렌더에서 애니메이션이 꺼진다
  }, [])
  return (
    <main className={intro ? 'start intro' : 'start'}>
      <section>
        <h1 className="reveal" style={{ '--d': '2.6s' }}>
          상상하는 직업까지,
          <br />
          <span className="mark">
            <em>한성이</em> 함께
          </span>{' '}
          걸어가요
        </h1>
        <p className="reveal" style={{ '--d': '3s' }}>
          목표 직업만 골라 주세요. 1학년 1학기부터 4학년 2학기까지,
          <br />꼭 맞는 과목으로 로드맵을 그려 드릴게요.
        </p>
        <div className="start-actions reveal" style={{ '--d': '3.4s' }}>
          <button className="start-button" onClick={onStart}>
            상상로드 시작하기
          </button>
          <button className="start-button sub" onClick={onGuide}>
            사용법 알아보기
          </button>
        </div>
        <form
          className="home-search reveal"
          style={{ '--d': '3.8s' }}
          onSubmit={(e) => {
            e.preventDefault()
            if (query.trim()) onSearch(query.trim())
          }}
        >
          <label htmlFor="home-q">궁금한 것이 있다면 길부기에게 물어보세요</label>
          <div className="home-search-box">
            <svg className="hs-ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
            <input id="home-q" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="예) 웹 개발자가 되려면 뭘 들어야 할까?" autoComplete="off" />
            <button type="submit" aria-label="검색">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
            </button>
          </div>
        </form>
      </section>
      <div className="walker">
        {FOOTPRINTS.map((f) => (
          <span
            key={f.k}
            className="foot"
            style={{ left: `calc(${f.x}% + ${f.s} * var(--stride))`, top: `${f.y}%`, width: `${f.w}%`, '--t': `${f.t}s` }}
          />
        ))}
        <div className="bugi-layer">
          <div className="shadow" />
          <div className="bugi" role="img" aria-label="걸어오는 상상부기">
            {['c1', 'c2', 'p1', 'p2', 's'].map((p) => (
              <img key={p} className={`pose pose-${p}`} src={`/pose-${p}.png`} alt="" />
            ))}
          </div>
        </div>
      </div>
    </main>
  )
}
