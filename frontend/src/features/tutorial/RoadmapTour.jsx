import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { STEPS } from './tutorialSteps.js'
import Spotlight, { animating, measureShapes } from './Spotlight.jsx'
import './tutorial.css'

// 상상로드 화면 위에서 바깥 요소부터 안쪽으로 하나씩 비추는 튜토리얼.
//   처음 한 번만 뜬다(브라우저 기준). X·Esc·끝내기를 누르면 다음부터 안 뜬다. force: 사용법 페이지의 '튜토리얼 다시 보기'로 연 경우
export const SEEN_KEY = 'courseway.tourSeen'
export const remPx = () => parseFloat(getComputedStyle(document.documentElement).fontSize)

const els = (sel) => (Array.isArray(sel) ? sel : [sel]).map((s) => document.querySelector(s)).filter(Boolean)
// 요소들을 모두 감싸는 영역(화면 좌표). 하나도 없거나 보이지 않으면 null
export function boundsOf(sel) {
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
  !!document.querySelector('.roadmap .semesters .sem li') && !!document.querySelector('.roadmap .panel') && !document.querySelector('.overlay') && !document.querySelector('.rm-status') && !animating('.roadmap')

// 단계마다 화면이 어떤 상태여야 하는지: 'top'(맨 위) / 'detail'(학기 크게 보기) / 'ec'(나의 비교과).
//   튜토리얼이 열고 닫기만 하고 과목 선택은 건드리지 않는다. 상태가 맞을 때까지 조금씩 다시 시도한다.
const $ = (q) => document.querySelector(q)
const closing = () => !!$('.d-back.out')
const detailOpen = () => !!$('.detail') && !closing()
const left = () => $('.rm-left')
function isAt(want) {
  const l = left()
  if (want === 'detail') return !!$('.detail') && !closing()
  if ($('.detail')) return false
  if (want === 'top') return !l || l.scrollTop < 6
  const ec = $('.ec')
  if (!l || !ec) return false
  // 비교과 영역의 윗변이 스크롤 영역 윗변에 닿았거나, 더 갈 곳이 없을 때 (offsetTop은 기준 요소가 달라 믿을 수 없어 화면 좌표로 잰다)
  return Math.abs(ec.getBoundingClientRect().top - l.getBoundingClientRect().top) < 12 || l.scrollTop >= l.scrollHeight - l.clientHeight - 4
}
function stepToward(want) {
  if (closing()) return // 닫히는 중이면 기다린다
  const l = left()
  if (want === 'detail') {
    if (!$('.detail')) ($('.semesters .sem:not(.past) > header') || $('.semesters .sem > header'))?.click()
    return
  }
  if (detailOpen()) return $('.d-back')?.click()
  if (want === 'top') return l?.scrollTo({ top: 0, behavior: 'instant' })
  const ec = $('.ec')
  if (ec && l) l.scrollTo({ top: l.scrollTop + ec.getBoundingClientRect().top - l.getBoundingClientRect().top, behavior: 'instant' })
}

// 말풍선 자리: 비추는 곳 오른쪽 → 왼쪽 → 아래 → 위 순서로 들어가는 곳, 없으면 화면 아래
export function place(r, bw, bh, vw, vh, gap, m) {
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v))
  const cy = clamp(r.y + r.h / 2 - bh / 2, m, vh - bh - m)
  const cx = clamp(r.x + r.w / 2 - bw / 2, m, vw - bw - m)
  if (vw - (r.x + r.w) >= bw + gap + m) return { x: r.x + r.w + gap, y: cy, side: 'r' }
  if (r.x >= bw + gap * 2) return { x: r.x - gap - bw, y: cy, side: 'l' }
  if (vh - (r.y + r.h) >= bh + gap * 2) return { x: cx, y: r.y + r.h + gap, side: 'b' }
  if (r.y >= bh + gap * 2) return { x: cx, y: r.y - gap - bh, side: 't' }
  return { x: (vw - bw) / 2, y: vh - bh - m, side: '' }
}

// 말풍선 꼬리: 구멍이 있는 쪽 가장자리에서 구멍 중심을 향해 튀어나온다 (--tx/--ty: 말풍선 안에서 꼬리 위치)
export function tailOf(pos, box) {
  if (!box || !pos.side) return { side: '' }
  return { side: pos.side, '--tx': `${Math.round(box.x + box.w / 2 - pos.x)}px`, '--ty': `${Math.round(box.y + box.h / 2 - pos.y)}px` }
}

// 위쪽 메뉴(헤더) 아래 끝의 화면 y. 건너뛰기 버튼이 헤더와 본문 경계에 걸리지 않게 실제 높이를 잰다
export function useHeaderBottom() {
  const [y, setY] = useState(0)
  useEffect(() => {
    const tick = () => setY((p) => { const r = document.querySelector('.header')?.getBoundingClientRect(); const v = r ? Math.round(r.bottom) : 0; return v === p ? p : v })
    tick()
    const t = setInterval(tick, 100)
    addEventListener('resize', tick)
    return () => { clearInterval(t); removeEventListener('resize', tick) }
  }, [])
  return y
}

export default function RoadmapTour({ force = false }) {
  const [list, setList] = useState(null) // 이 화면에서 비출 수 있는 단계들 (시작할 때 한 번 정한다)
  const [done, setDone] = useState(() => !force && !!localStorage.getItem(SEEN_KEY))
  const [i, setI] = useState(0) // 가려는 단계 (연타하면 앞서간다)
  const headerY = useHeaderBottom()
  const [shown, setShown] = useState(0) // 화면이 맞춰져서 실제로 보이는 단계
  const iRef = useRef(0)
  const dirRef = useRef(1) // 마지막으로 넘긴 방향 (못 찾은 단계를 건너뛸 때 쓴다)
  const [box, setBox] = useState(undefined) // 지금 구멍들을 감싸는 영역 (말풍선이 따라간다)
  const [bh, setBh] = useState(0)
  const [vp, setVp] = useState({ w: innerWidth, h: innerHeight })
  const bubble = useRef(null)
  const goRef = useRef(() => {})
  const moveRef = useRef(() => {})

  const close = () => {
    stepToward('top')
    localStorage.setItem(SEEN_KEY, '1')
    setDone(true)
  }

  // 화면이 준비될 때까지 기다렸다가 시작한다 (로드맵이 안 뜨거나 모달이 떠 있으면 계속 대기)
  useEffect(() => {
    if (done || list) return
    let okFor = 0
    let prev = ''
    const t = setInterval(() => {
      // 준비된 상태가 0.4초(4번) 이어지고, 위쪽 메뉴·학기 영역·패널의 위치가 변하지 않을 때 시작 (카드가 올라오는 모션까지 기다리지는 않는다)
      const sig = ['.header', '.roadmap .semesters', '.roadmap .panel'].map((q) => { const r = document.querySelector(q)?.getBoundingClientRect(); return r ? [r.left, r.top, r.width, r.height].map(Math.round).join() : '' }).join('|')
      okFor = ready() && sig === prev ? okFor + 1 : 0
      prev = sig
      if (okFor >= 4) {
        const avail = STEPS.filter((s) => (s.ctx ? document.querySelector(s.need) : boundsOf(s.sel)))
        if (avail.length) setList(avail)
        else setDone(true)
        clearInterval(t)
      }
    }, 100)
    return () => clearInterval(t)
  }, [done, list])

  const s = list?.[shown] // 지금 보이는 단계 (구멍과 말풍선은 항상 이 단계 기준)
  iRef.current = i

  // 가려는 단계가 바뀌면 (연타 중에는 마지막 단계만) 화면을 그 단계 상태로 맞춘 뒤 한 번에 바꿔 보인다.
  //   0.12초 동안 입력이 없을 때 시작 → 0.1초마다 확인 → 맞으면 0.15초 뒤 표시 → 1.5초가 지나도 안 되면 있는 그대로 표시하거나, 대상이 없으면 건너뛴다
  useEffect(() => {
    const t = list?.[i]
    if (!t) return
    const want = t.ctx || 'top'
    let n = 0
    let iv = 0
    let late = 0
    const show = () => setShown(i)
    if (isAt(want)) {
      // 화면 상태가 이미 맞으면 기다리지 않고 바로 보인다
      show()
      return
    }
    const start = setTimeout(() => {
      iv = setInterval(() => {
        if (isAt(want)) {
          clearInterval(iv)
          late = setTimeout(show, 150)
          return
        }
        stepToward(want)
        if (++n > 15) {
          clearInterval(iv)
          const found = t.ctx || measureShapes(t.sel, { union: t.union, all: t.all }).length > 0
          const nx = i + dirRef.current
          if (found || nx < 0 || nx >= list.length) show()
          else setI(nx) // 대상을 못 찾으면 멈추지 않고 건너뛴다
        }
      }, 100)
    }, 120)
    return () => {
      clearTimeout(start)
      clearInterval(iv)
      clearTimeout(late) // 단계가 빨리 바뀌어도 이전 단계의 '준비됨'이 새 단계에 새지 않게
    }
  }, [i, list])
  useEffect(() => () => stepToward('top'), [])
  useEffect(() => {
    const on = () => setVp((p) => (p.w === innerWidth && p.h === innerHeight ? p : { w: innerWidth, h: innerHeight }))
    addEventListener('resize', on)
    return () => removeEventListener('resize', on)
  }, [])

  // 튜토리얼 중에는 스크롤바 자리를 고정해 화면 폭이 변하지 않게 한다
  useEffect(() => {
    if (!list || done) return
    document.documentElement.classList.add('tut-on')
    return () => document.documentElement.classList.remove('tut-on')
  }, [list, done])

  useLayoutEffect(() => {
    const h = bubble.current?.offsetHeight
    if (h && Math.abs(h - bh) > 1) setBh(h)
  })

  // 튜토리얼 중에는 휠·키가 아래 화면을 움직이지 않게 막고, 키보드로 단계를 넘긴다
  useEffect(() => {
    if (!list || done) return // 튜토리얼이 끝나면 휠·키 가로채기를 반드시 푼다
    // 다음 단계로 (마지막이면 끝내기)
    // 다음(+1)/이전(-1): 연타하면 가려는 단계가 앞서가고 화면은 마지막 단계에 맞춰 따라온다. 마지막에서 다음이면 끝내기
    const move = (d) => {
      dirRef.current = d
      if (d > 0 && iRef.current >= list.length - 1) return close()
      setI((n) => Math.max(0, Math.min(list.length - 1, n + d)))
    }
    const go = () => move(1)
    goRef.current = go
    moveRef.current = move
    const onWheel = (e) => {
      e.preventDefault()
      e.stopImmediatePropagation()
    }
    const onKey = (e) => {
      const next = ['ArrowRight', 'Enter', ' '].includes(e.key)
      const prev = e.key === 'ArrowLeft'
      if (!next && !prev && e.key !== 'Escape') {
        // 말풍선 밖에서는 나머지 키(Tab, 스페이스, 위아래 키 등)도 아래 화면에 닿지 않게 막는다
        if (!bubble.current?.contains(e.target)) {
          e.preventDefault()
          e.stopImmediatePropagation()
        }
        return
      }
      e.preventDefault()
      e.stopImmediatePropagation()
      if (e.key === 'Escape') close()
      else if (next) move(1)
      else move(-1)
    }
    addEventListener('wheel', onWheel, { capture: true, passive: false })
    addEventListener('keydown', onKey, true)
    return () => {
      removeEventListener('wheel', onWheel, true)
      removeEventListener('keydown', onKey, true)
    }
  }, [list, done]) // eslint-disable-line react-hooks/exhaustive-deps

  if (done || !list || !s) return null
  const guest = !!document.querySelector('.login-button')
  const text = typeof s.text === 'function' ? s.text({ guest }) : s.text
  const last = i === list.length - 1
  const rem = remPx()
  const bw = Math.min(26 * rem, vp.w - 2 * rem)
  const px = (v) => `${Math.round(v)}px`
  const R = box || null
  const pos = R ? place(R, bw, bh || 12 * rem, vp.w, vp.h, 1.5 * rem, 1 * rem) : { x: (vp.w - bw) / 2, y: (vp.h - (bh || 12 * rem)) / 2 }

  return (
    <div className="tut" role="dialog" aria-modal="true" aria-label="상상로드 튜토리얼">
      <Spotlight measure={() => (i !== shown ? [] : measureShapes(s.sel, { union: s.union, all: s.all }))} onBox={setBox} />

      <div className="tut-shield" onClick={() => goRef.current()} />
      <button className="tut-x" style={{ top: `${headerY + remPx()}px` }} onClick={close}>
        튜토리얼 건너뛰기
      </button>

      {box !== undefined && i === shown && (
      <div className="tut-bubble" key={shown} ref={bubble} data-side={pos.side || undefined} style={{ left: px(pos.x), top: px(pos.y), width: px(bw), ...tailOf(pos, R) }}>
        <div className="tut-body">
          <p className="tut-step">{shown + 1} / {list.length}</p>
          <h2>{s.title}</h2>
          <p className="tut-text">{text}</p>
          <div className="tut-nav">
            <span>
              {i > 0 && <button onClick={() => moveRef.current(-1)}>이전</button>}
              <button className="primary" autoFocus onClick={() => moveRef.current(1)}>
                {last ? '끝내기' : '다음 →'}
              </button>
            </span>
          </div>
        </div>
      </div>
      )}
    </div>
  )
}
