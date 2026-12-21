import { useEffect, useState } from 'react'

let played = false // 새로고침하기 전까지는 한 번만 재생

// 한성대학교를 눌렀을 때처럼 애니메이션을 다시 보여주고 싶을 때 쓴다
export function replayIntro() {
  played = false
}

// 한 걸음 시간(초). styles/base.css의 .start --step과 같은 값으로 맞춘다
const STEP = 0.3
const WALK = STEP * 4 // 다 걸어오는 데 걸리는 시간
// 다 걸어온 뒤 글자가 차례로 올라온다 (제목, 설명, 버튼, 검색창)
const REVEAL = [0, 0.4, 0.8, 1.2].map((d) => `${WALK + d}s`)
const INTRO_END = (WALK + 1.2 + 0.7) * 1000 // 마지막 글자 애니메이션이 끝나는 시각(ms)

// 한 걸음이 시작될 때 발이 땅에 닿고 발자국이 찍힌다.
// x, y, w는 부기 그림 기준 %, s는 그 시점에 부기가 아직 남은 걸음 수, t는 찍히는 시각
const FOOTPRINTS = [
  { k: 1, x: 45, y: 95.2, w: 18, s: 4, t: 0 },
  { k: 2, x: 45, y: 97, w: 18, s: 3, t: STEP },
  { k: 3, x: 45, y: 95.2, w: 18, s: 2, t: STEP * 2 },
  { k: 4, x: 45, y: 97, w: 18, s: 1, t: STEP * 3 },
]

export default function StartPage({ onStart, onGuide, onSearch }) {
  const [query, setQuery] = useState('')
  const [intro, setIntro] = useState(() => !played)
  useEffect(() => {
    played = true // 렌더 중에 바꾸면 개발 모드(StrictMode)의 두 번째 렌더에서 애니메이션이 꺼진다
  }, [])

  // 애니메이션 중에 Space를 누르면 건너뛰고 다 걸어온 화면을 바로 보여준다
  useEffect(() => {
    if (!intro) return
    const onKey = (e) => {
      // 글을 쓰는 칸에서는 그대로 띄어쓰기. 버튼(로고 등)에 포커스가 있으면 Space가 그 버튼을 눌러
      // 애니메이션이 처음부터 다시 시작되므로, 버튼 동작을 막고 포커스를 뺀 뒤 건너뛴다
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
  return (
    <main className={intro ? 'start intro' : 'start'}>
      <section>
        <h1 className="reveal" style={{ '--d': REVEAL[0] }}>
          상상하는 직업까지,
          <br />
          <span className="mark">
            <em>한성이</em> 함께
          </span>{' '}
          걸어가요
        </h1>
        <p className="reveal" style={{ '--d': REVEAL[1] }}>
          목표 직업만 골라 주세요. 1학년 1학기부터 4학년 2학기까지,
          <br />꼭 맞는 과목으로 로드맵을 그려 드릴게요.
        </p>
        <div className="start-actions reveal" style={{ '--d': REVEAL[2] }}>
          <button className="start-button" onClick={onStart}>
            상상로드 시작하기
          </button>
          <button className="start-button sub" onClick={onGuide}>
            사용법 알아보기
          </button>
        </div>
        <form
          className="home-search reveal"
          style={{ '--d': REVEAL[3] }}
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
