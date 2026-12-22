import { useEffect, useState } from 'react'
import { SEEN_KEY, place, remPx, tailOf, useHeaderBottom } from './RoadmapTour.jsx'
import Spotlight, { animating, measureShapes } from './Spotlight.jsx'
import './tutorial.css'

// 상상로드 시작 모달 안내(튜토리얼 1부). 모달의 화면이 바뀔 때마다 그 화면을 비추는 안내가 한 번씩 뜬다.
//   튜토리얼이 대신 누르지는 않는다. 안내가 떠 있는 동안 투명한 막이 클릭을 받아 안내만 닫는다 (모든 화면 같음).
//   X를 누르면 로드맵 튜토리얼(2부)과 같은 기록(SEEN_KEY)이 남아 둘 다 다시 뜨지 않는다. '알겠어요'는 이 화면의 안내만 닫는다.
//   안내를 바꾸려면 아래 SCREENS만 고친다. sel은 비출 곳의 CSS 선택자(배열이면 모두 감싸는 영역).
const CARDS = '.mc-list li:not(.off) .mc-card' // 지금 보이는 카드 전부 (카드마다 구멍 하나)
const SCREENS = {
  entry: { sel: '.entry-card', all: true, title: '시작 방법 고르기', text: '직업이 정해져 있으면 왼쪽, 트랙부터 보고 싶으면 오른쪽을 눌러요.' },
  job: { sel: ['.jp-search', '.jp-cols'], title: '직업 고르기', text: "분야를 고르고 직업을 누른 뒤 '시작 →'을 눌러요. 직업 이름을 검색해도 돼요." },
  jobTracks: { sel: CARDS, all: true, title: '추천 트랙 조합', text: '직업에 맞는 트랙 조합이에요. 마음에 드는 조합을 골라 눌러요.' },
  track: { sel: ['.jp-search', '.jp-cols', '.jp-foot'], title: '트랙 고르기', text: "트랙 2개 또는 학과 1개를 고르고 '시작 →'을 눌러요." },
  trackJobs: { sel: CARDS, all: true, title: '추천 직업', text: '고른 트랙에 어울리는 직업이에요. 마음에 드는 직업을 골라 누르면 로드맵이 만들어져요.' },
}

// 지금 모달이 어느 화면인지 (요소와 제목으로 알아낸다. 못 알아내면 null)
function screenNow() {
  const q = (s) => document.querySelector(s)
  if (q('.overlay .entry')) return 'entry'
  const title = q('.overlay .match-top')?.textContent ?? ''
  if (q('.overlay .match-list')) return title.includes('트랙 조합') ? 'jobTracks' : title.includes('직업') ? 'trackJobs' : null
  if (q('.overlay .jp-cols')) return (q('.overlay #modal-title')?.textContent ?? '').includes('트랙') ? 'track' : 'job'
  return null
}

export default function StartCoach({ force = false, onReplay }) {
  const [done, setDone] = useState(() => !force && !!localStorage.getItem(SEEN_KEY))
  const headerY = useHeaderBottom()
  const [skipped, setSkipped] = useState([]) // '알겠어요'로 닫은 화면들
  const [screen, setScreen] = useState(null)
  const [box, setBox] = useState(undefined)
  const [present, setPresent] = useState(false) // 비출 곳이 화면에 있는가
  const [frame, setFrame] = useState(null) // 첫 화면 모달 아래 위치 (이미 본 사람에게 보기 버튼을 둘 곳)
  const [vp, setVp] = useState({ w: innerWidth, h: innerHeight })

  const cur = screen && !skipped.includes(screen) ? SCREENS[screen] : null

  useEffect(() => {
    let raf = 0
    let last = 0
    let stable = { key: '', n: 0 }
    const tick = (t) => {
      if (t - last > 100) {
        last = t
        const n = screenNow()
        setScreen((p) => (n === p ? p : n))
        if (done) {
          // 이미 본 사람: 첫 화면에서 '튜토리얼 보기' 버튼 자리만 따라간다
          const f = n === 'entry' ? document.querySelector('.overlay .modal-frame')?.getBoundingClientRect() : null
          setFrame((p) => { const v = f ? { y: Math.round(f.bottom), x: Math.round(f.left + f.width / 2) } : null; return JSON.stringify(v) === JSON.stringify(p) ? p : v })
          raf = requestAnimationFrame(tick)
          return
        }
        // 비출 곳이 있고, 열리는 모션이 끝났고, 위치가 0.4초(4번) 동안 변하지 않을 때만 안내를 보인다 (비어 있는 모달 위에 어둠이 먼저 뜨지 않게)
        const sh = n ? measureShapes(SCREENS[n].sel, { all: SCREENS[n].all, clip: '.overlay .modal-frame' }) : []
        const key = n + JSON.stringify(sh)
        if (!sh.length || animating('.overlay') || key !== stable.key) stable = { key, n: 0 }
        else stable.n++
        setPresent(stable.n >= 4)
      }
      setVp((p) => (p.w === innerWidth && p.h === innerHeight ? p : { w: innerWidth, h: innerHeight }))
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [done])

  // Esc로도 닫는다 (모달의 Esc보다 먼저 받아서 튜토리얼만 닫는다)
  useEffect(() => {
    if (done) return
    const onKey = (e) => {
      if (e.key !== 'Escape' || !cur || !present) return
      e.preventDefault()
      e.stopImmediatePropagation()
      close()
    }
    addEventListener('keydown', onKey, true)
    return () => removeEventListener('keydown', onKey, true)
  }) // eslint-disable-line react-hooks/exhaustive-deps

  const close = () => {
    localStorage.setItem(SEEN_KEY, '1')
    setDone(true)
  }

  if (done) {
    if (!frame || !onReplay) return null
    return (
      <button className="tut-replay" style={{ left: `${frame.x}px`, top: `${frame.y + 16}px` }} onClick={onReplay}>
        튜토리얼 보기
      </button>
    )
  }
  if (!cur || !present) return null
  const rem = remPx()
  const bw = Math.min(26 * rem, vp.w - 2 * rem)
  const bh = 14 * rem
  const pos = box ? place(box, bw, bh, vp.w, vp.h, 1.5 * rem, 1 * rem) : { x: (vp.w - bw) / 2, y: (vp.h - bh) / 2 }
  const px = (v) => `${Math.round(v)}px`

  return (
    <div className="tut coach" role="region" aria-label="상상로드 시작 안내">
      <Spotlight measure={() => measureShapes(cur.sel, { all: cur.all, clip: '.overlay .modal-frame' })} onBox={setBox} />
      <div className="tut-shield" onClick={() => setSkipped((l) => [...l, screen])} />
      <button className="tut-x" style={{ top: `${headerY + rem}px` }} onClick={close}>
        튜토리얼 건너뛰기
      </button>
      {box !== undefined && (
      <div className="tut-bubble" key={screen} data-side={pos.side || undefined} style={{ left: px(pos.x), top: px(pos.y), width: px(bw), ...tailOf(pos, box) }}>
        <div className="tut-body">
          <h2>{cur.title}</h2>
          <p className="tut-text">{cur.text}</p>
          <div className="tut-nav">
            <span>
              <button className="primary" onClick={() => setSkipped((l) => [...l, screen])}>알겠어요</button>
            </span>
          </div>
        </div>
      </div>
      )}
    </div>
  )
}
