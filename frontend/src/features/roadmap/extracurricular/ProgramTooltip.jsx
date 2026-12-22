import { useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { typeInfo } from './programTypes.js'

const GAP = 8 // 줄과 말풍선 사이
const MARGIN = 12 // 화면 가장자리 여백

// 프로그램 줄에 마우스를 올리면 뜨는 말풍선. 칸 스크롤에 잘리지 않게 body에 띄운다.
//   anchor: 줄의 화면 좌표(getBoundingClientRect), limitRight: 말풍선이 넘지 않을 오른쪽 끝(사이드바 왼쪽)
//   기본은 줄의 왼쪽에 맞춰 오른쪽으로 펼치고, 오른쪽 끝을 넘으면 왼쪽으로 펼친다. 아래 공간이 모자라면 위로 뒤집는다.
export default function ProgramTooltip({ program, anchor, limitRight, onEnter, onLeave }) {
  const ref = useRef(null)
  const [pos, setPos] = useState(null)

  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.maxHeight = ''
    const w = el.offsetWidth
    const h = el.offsetHeight
    let left = anchor.left
    if (left + w > limitRight) left = anchor.right - w
    left = Math.max(MARGIN, Math.min(left, window.innerWidth - w - MARGIN))
    const below = window.innerHeight - anchor.bottom - GAP - MARGIN
    const above = anchor.top - GAP - MARGIN
    const up = h > below && above > below
    const avail = Math.max(up ? above : below, 120)
    const hh = Math.min(h, avail)
    const top = up ? anchor.top - GAP - hh : anchor.bottom + GAP
    setPos({ left, top, maxHeight: h > avail ? avail : null, up, caret: Math.min(Math.max(anchor.left + 28 - left, 16), w - 16) })
  }, [program, anchor, limitRight])

  const t = typeInfo(program.type)
  return createPortal(
    <div
      ref={ref}
      className={`ec-tip${pos?.up ? ' up' : ''}`}
      role="tooltip"
      style={pos ? { left: pos.left, top: pos.top, maxHeight: pos.maxHeight ?? undefined, '--caret': `${pos.caret}px` } : { left: 0, top: 0, visibility: 'hidden' }}
      onMouseEnter={onEnter}
      onMouseLeave={onLeave}
    >
      <h4>{program.title}</h4>
      <p className="ec-tip-meta">
        <span className={`ec-type ${t.key}`}>{program.type}</span>
        <b>+{program.point}점</b>
        {program.done && <em>이수 완료</em>}
      </p>
      {program.summary && <div className="ec-tip-desc">{program.summary}</div>}
      <dl className="ec-tip-dates">
        {program.applyText && (<><dt>신청</dt><dd>{program.applyText}</dd></>)}
        {program.runText && (<><dt>운영</dt><dd>{program.runText}</dd></>)}
      </dl>
      {program.url && !program.done && (
        <a className="ec-tip-link" href={program.url} target="_blank" rel="noopener noreferrer">
          신청하러 가기 <span aria-hidden="true">↗</span>
        </a>
      )}
    </div>,
    document.body,
  )
}
