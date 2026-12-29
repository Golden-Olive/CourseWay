import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react'

// 진로로드맵(과목 + 이수한 비교과)·추천 비교과가 함께 쓰는 조각: 제목 줄, 구분 보기, 마우스를 올리면 뜨는 설명

const DRAWN = '.cr-head, .cr-box, .cr-year, .cr-area, .cr-box h3, .cr-box li'

// 스크롤해서 화면에 들어온 것부터 왼쪽 위에서 오른쪽 아래로 차례로 그린다. 한 번 그린 것은 다시 숨기지 않는다
//   section에 ref로 붙인다. 보였다는 표시는 data-seen이고 움직임은 career.css에 있다
export function useDraw() {
  const root = useRef(null)
  const seer = useRef(null)
  useEffect(() => {
    const watched = new WeakSet()
    const observer = new IntersectionObserver(
      (entries) => {
        const shown = entries.filter((e) => e.isIntersecting)
        const top = Math.min(...shown.map((e) => e.boundingClientRect.top))
        for (const { target, boundingClientRect: r } of shown) {
          target.style.setProperty('--draw', `${Math.round((r.left / window.innerWidth) * 260 + Math.min(r.top - top, window.innerHeight) * 0.45)}ms`)
          target.dataset.seen = ''
          observer.unobserve(target)
        }
      },
      { rootMargin: '100000px 0px -6% 0px' }, // 위로 지나간 것은 이미 본 것으로 치고, 아래에서는 조금 들어온 뒤에 그린다
    )
    seer.current = { observer, watched }
    return () => observer.disconnect()
  }, [])
  // 자료가 늦게 와서 새로 생긴 칸도 지켜본다
  useEffect(() => {
    const { observer, watched } = seer.current
    root.current.querySelectorAll(DRAWN).forEach((el) => {
      if (watched.has(el)) return
      watched.add(el)
      observer.observe(el)
    })
  })
  return root
}

// 제목 줄. filter: '이수구분 보기' 같은 KindFilter, children: 오른쪽 끝에 둘 것(범례)
export function SectionHead({ id, title, filter, children }) {
  return (
    <div className="cr-head">
      <h2 id={id}>{title}</h2>
      {filter}
      {children}
    </div>
  )
}

// 제목 옆에서 오른쪽으로 펼쳐지는 구분 목록. 하나를 고르면 해당 칸만 그 색으로 칠한다(다시 누르거나 Esc면 해제)
//   items: [{ key, label, disabled }] (색은 career.css의 .k-<key>), focus: 고른 key, onFocus(key | null)
export function KindFilter({ label, items, focus, onFocus }) {
  const id = useId()
  const [open, setOpen] = useState(false)
  useEffect(() => {
    if (!focus) return
    const onKey = (e) => e.key === 'Escape' && onFocus(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [focus, onFocus])

  const toggle = () => {
    setOpen(!open)
    onFocus(null)
  }
  return (
    <>
      <button type="button" className={`cr-kinds-toggle${open ? ' open' : ''}`} aria-expanded={open} aria-controls={id} onClick={toggle}>
        {label} 보기
        <svg viewBox="0 0 6 10" aria-hidden="true">
          <path d="M1 1l4 4-4 4" />
        </svg>
      </button>
      {open && (
        <div id={id} className={`cr-kinds${focus ? ' picking' : ''}`} role="group" aria-label={label}>
          {items.map((f) => (
            <button key={f.key} type="button" className={`k-${f.key}${focus === f.key ? ' on' : ''}`} aria-pressed={focus === f.key} disabled={f.disabled} onClick={() => onFocus(focus === f.key ? null : f.key)}>
              {f.label}
            </button>
          ))}
        </div>
      )}
    </>
  )
}

// 설명을 띄울 칸. 돌려주는 값: [{ item, at } | null, 칸에 붙일 이벤트를 만드는 함수]
export function useTip() {
  const [tip, setTip] = useState(null)
  // 스크롤하면 설명이 칸에서 떨어지므로 닫는다
  useEffect(() => {
    if (!tip) return
    const close = () => setTip(null)
    window.addEventListener('scroll', close, true)
    return () => window.removeEventListener('scroll', close, true)
  }, [tip])
  const tipProps = useCallback((item) => {
    const show = (e) => setTip({ item, at: e.currentTarget.getBoundingClientRect() })
    const hide = () => setTip(null)
    return { onMouseEnter: show, onMouseLeave: hide, onFocus: show, onBlur: hide }
  }, [])
  return [tip, tipProps]
}

const LONG = 180 // 설명이 이보다 길면 상자를 넓혀 높이를 줄인다

// 설명 상자. 글을 자르지 않고 상자를 글 길이에 맞춘다. document.body에 그린다(createPortal은 부르는 쪽)
//   at: 칸의 위치, facts: [{ text, kind }] (kind: 글자색을 정하는 구분 key), text: 설명, children: 설명 아래에 더 쓸 것
//   자리: 칸 아래 → 위 → (둘 다 모자라면) 옆. 화면 밖으로 나가지 않게 한다
export function TipBox({ at, title, facts, text, children }) {
  const box = useRef(null)
  const [pos, setPos] = useState(null)
  useLayoutEffect(() => {
    const { offsetWidth: w, offsetHeight: h } = box.current
    const gap = parseFloat(getComputedStyle(document.documentElement).fontSize) / 2
    const edge = gap * 2
    const clamp = (v, size, max) => Math.max(edge, Math.min(v, max - size - edge))
    const { innerWidth: W, innerHeight: H } = window
    if (at.bottom + gap + h + edge <= H) return setPos({ left: clamp(at.left, w, W), top: at.bottom + gap })
    if (at.top - gap - h >= edge) return setPos({ left: clamp(at.left, w, W), top: at.top - gap - h })
    const right = at.right + gap + w + edge <= W
    setPos({ left: right ? at.right + gap : Math.max(edge, at.left - gap - w), top: clamp(at.top, h, H) })
  }, [at, title, text])

  return (
    <div ref={box} className={`cr-tip${text?.length > LONG ? ' long' : ''}`} role="tooltip" style={pos ?? { left: 0, top: 0, visibility: 'hidden' }}>
      <b>{title}</b>
      <small>
        {facts.map((f, i) => (
          <span key={f.text}>
            {i > 0 && ' · '}
            <span className={f.kind ? `kind k-${f.kind}` : undefined}>{f.text}</span>
          </span>
        ))}
      </small>
      {text && <p>{text}</p>}
      {children}
    </div>
  )
}
