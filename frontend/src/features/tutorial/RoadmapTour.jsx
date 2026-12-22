import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { STEPS } from './tutorialSteps.js'
import './tutorial.css'

// 상상로드 화면 위에서 바깥 요소부터 안쪽으로 하나씩 비추는 튜토리얼.
//   처음 한 번만 뜬다(브라우저 기준). X·Esc·끝내기를 누르면 다음부터 안 뜬다. force: 사용법 페이지의 '튜토리얼 다시 보기'로 연 경우
const SEEN_KEY = 'courseway.tourSeen'
const remPx = () => parseFloat(getComputedStyle(document.documentElement).fontSize)

const els = (sel) => (Array.isArray(sel) ? sel : [sel]).map((s) => document.querySelector(s)).filter(Boolean)
// 요소들을 모두 감싸는 영역(화면 좌표). 하나도 없거나 보이지 않으면 null
function boundsOf(sel) {
  const rs = els(sel).map((e) => e.getBoundingClientRect()).filter((r) => r.width > 0 && r.height > 0)
  if (!rs.length) return null
  const l = Math.min(...rs.map((r) => r.left))
  const t = Math.min(...rs.map((r) => r.top))
  const r = Math.max(...rs.map((r) => r.right))
  const b = Math.max(...rs.map((r) => r.bottom))
  return { x: l, y: t, w: r - l, h: b - t }
}
// 상상로드 화면이 다 뜨고(직업 선택 창·시작 모달이 없고) 학기 카드가 있는지
// 직업을 분석하거나 로드맵을 만드는 중(.rm-status 안내)에는 시작하지 않고, 과목이 실제로 그려진 뒤에만 시작한다
const ready = () =>
  !!document.querySelector('.roadmap .semesters .sem li') && !!document.querySelector('.roadmap .panel') && !document.querySelector('.overlay') && !document.querySelector('.rm-status')

// 튜토리얼이 열어 두는 곳(학기 크게 보기 / 나의 비교과). 열고 닫기만 하고 과목 선택은 건드리지 않는다
const click = (sel) => document.querySelector(sel)?.click()
const CTX = {
  detail: {
    enter: () => (document.querySelector('.semesters .sem:not(.past) > header') || document.querySelector('.semesters .sem > header'))?.click(),
    leave: () => click('.detail .d-back'),
  },
  ec: { enter: () => click('.ec-down'), leave: () => click('.ec-top') },
}

// 말풍선 자리: 비추는 곳 오른쪽 → 왼쪽 → 아래 → 위 순서로 들어가는 곳, 없으면 화면 아래
function place(r, bw, bh, vw, vh, gap, m) {
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v))
  const cy = clamp(r.y + r.h / 2 - bh / 2, m, vh - bh - m)
  const cx = clamp(r.x + r.w / 2 - bw / 2, m, vw - bw - m)
  if (vw - (r.x + r.w) >= bw + gap * 2) return { x: r.x + r.w + gap, y: cy }
  if (r.x >= bw + gap * 2) return { x: r.x - gap - bw, y: cy }
  if (vh - (r.y + r.h) >= bh + gap * 2) return { x: cx, y: r.y + r.h + gap }
  if (r.y >= bh + gap * 2) return { x: cx, y: r.y - gap - bh }
  return { x: (vw - bw) / 2, y: vh - bh - m }
}

export default function RoadmapTour({ force = false }) {
  const [list, setList] = useState(null) // 이 화면에서 비출 수 있는 단계들 (시작할 때 한 번 정한다)
  const [done, setDone] = useState(() => !force && !!localStorage.getItem(SEEN_KEY))
  const [i, setI] = useState(0)
  const [rect, setRect] = useState(null)
  const [bh, setBh] = useState(0)
  const [vp, setVp] = useState({ w: innerWidth, h: innerHeight })
  const bubble = useRef(null)
  const ctxRef = useRef(null)

  // 단계가 열어 둘 곳이 바뀌면 이전 곳을 닫고 새 곳을 연다
  const setCtx = (next) => {
    const cur = ctxRef.current
    if (cur === next) return
    if (cur) CTX[cur].leave()
    if (next) CTX[next].enter()
    ctxRef.current = next
  }

  const close = () => {
    setCtx(null)
    localStorage.setItem(SEEN_KEY, '1')
    setDone(true)
  }

  // 화면이 준비될 때까지 기다렸다가 시작한다 (로드맵이 안 뜨거나 모달이 떠 있으면 계속 대기)
  useEffect(() => {
    if (done || list) return
    let okFor = 0
    const t = setInterval(() => {
      okFor = ready() ? okFor + 1 : 0
      if (okFor >= 5) {
        // 1.5초 동안 계속 준비된 상태(분석이 끝나고 애니메이션도 끝난 뒤)
        const avail = STEPS.filter((s) => (s.ctx ? document.querySelector(s.need) : boundsOf(s.sel)))
        if (avail.length) setList(avail)
        else setDone(true)
        clearInterval(t)
      }
    }, 300)
    return () => clearInterval(t)
  }, [done, list])

  const s = list?.[i]
  useEffect(() => {
    if (s) setCtx(s.ctx || null)
  }, [s]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => setCtx(null), []) // eslint-disable-line react-hooks/exhaustive-deps
  // 비추는 곳을 따라간다 (스크롤·애니메이션 중에도)
  useEffect(() => {
    if (!s) return
    let raf = 0
    const tick = () => {
      const b = boundsOf(s.sel)
      const pad = remPx() * 0.5
      const n = b && { x: b.x - pad, y: b.y - pad, w: b.w + pad * 2, h: b.h + pad * 2 }
      setRect((p) => (!n ? null : p && ['x', 'y', 'w', 'h'].every((k) => Math.abs(p[k] - n[k]) < 0.5) ? p : n))
      setVp((p) => (p.w === innerWidth && p.h === innerHeight ? p : { w: innerWidth, h: innerHeight }))
      raf = requestAnimationFrame(tick)
    }
    tick()
    return () => cancelAnimationFrame(raf)
  }, [s])

  useLayoutEffect(() => {
    const h = bubble.current?.offsetHeight
    if (h && Math.abs(h - bh) > 1) setBh(h)
  })

  // 튜토리얼 중에는 휠·키가 아래 화면을 움직이지 않게 막고, 키보드로 단계를 넘긴다
  useEffect(() => {
    if (!list) return
    const onWheel = (e) => {
      e.preventDefault()
      e.stopImmediatePropagation()
    }
    const onKey = (e) => {
      const next = ['ArrowRight', 'Enter'].includes(e.key)
      const prev = e.key === 'ArrowLeft'
      if (!next && !prev && e.key !== 'Escape') return
      e.preventDefault()
      e.stopImmediatePropagation()
      if (e.key === 'Escape') close()
      else if (next) setI((n) => (n >= list.length - 1 ? n : n + 1))
      else setI((n) => Math.max(0, n - 1))
    }
    addEventListener('wheel', onWheel, { capture: true, passive: false })
    addEventListener('keydown', onKey, true)
    return () => {
      removeEventListener('wheel', onWheel, true)
      removeEventListener('keydown', onKey, true)
    }
  }, [list]) // eslint-disable-line react-hooks/exhaustive-deps

  if (done || !list || !s) return null
  const guest = !!document.querySelector('.login-button')
  const text = typeof s.text === 'function' ? s.text({ guest }) : s.text
  const last = i === list.length - 1
  const rem = remPx()
  const bw = Math.min(34 * rem, vp.w - 2 * rem)
  const R = rect
  const pos = R ? place(R, bw, bh || 12 * rem, vp.w, vp.h, 1.5 * rem, 1 * rem) : { x: (vp.w - bw) / 2, y: (vp.h - (bh || 12 * rem)) / 2 }
  const hx = R ? Math.max(0, R.x) : 0
  const hy = R ? Math.max(0, R.y) : 0
  const hr = R ? Math.min(vp.w, R.x + R.w) : 0
  const hb = R ? Math.min(vp.h, R.y + R.h) : 0
  const px = (v) => `${Math.round(v)}px`

  return (
    <div className="tut" role="dialog" aria-modal="true" aria-label="상상로드 튜토리얼">
      {R ? (
        <>
          <div className="tut-dim" style={{ left: 0, top: 0, width: '100%', height: px(hy) }} />
          <div className="tut-dim" style={{ left: 0, top: px(hb), width: '100%', height: px(vp.h - hb) }} />
          <div className="tut-dim" style={{ left: 0, top: px(hy), width: px(hx), height: px(hb - hy) }} />
          <div className="tut-dim" style={{ left: px(hr), top: px(hy), width: px(vp.w - hr), height: px(hb - hy) }} />
          <div className="tut-hole" style={{ left: px(hx), top: px(hy), width: px(hr - hx), height: px(hb - hy) }} />
        </>
      ) : (
        <div className="tut-dim" style={{ left: 0, top: 0, width: '100%', height: '100%' }} />
      )}

      <button className="tut-x" onClick={close}>
        ✕ 닫기
      </button>

      <div className="tut-bubble" ref={bubble} style={{ left: px(pos.x), top: px(pos.y), width: px(bw) }}>
        <img className="tut-bugi" src="/guide/bugi-teach.png" alt="" />
        <div className="tut-body">
          <p className="tut-step">{i + 1} / {list.length}</p>
          <h2>{s.title}</h2>
          <p className="tut-text">{text}</p>
          <div className="tut-nav">
            <button className="tut-skip" onClick={close}>건너뛰기</button>
            <span>
              {i > 0 && <button onClick={() => setI(i - 1)}>이전</button>}
              <button className="primary" autoFocus onClick={() => (last ? close() : setI(i + 1))}>
                {last ? '끝내기' : '다음 →'}
              </button>
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
