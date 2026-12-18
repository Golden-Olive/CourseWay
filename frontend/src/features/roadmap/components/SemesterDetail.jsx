import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { COURSE_DESC, unitDesc, courseUnits, courseType, TYPE_LABEL } from '../../../mocks/courseInfo.js'

const EASE = 'cubic-bezier(.22, 1, .36, 1)'
const reduce = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

// 눌렀던 학기 카드 모양의 창에서 전체 영역으로 (또는 그 반대로) 펼쳐지는 clip-path
function windowFrom(root, origin) {
  const r = root.getBoundingClientRect()
  const top = Math.max(0, origin.top - r.top)
  const left = Math.max(0, origin.left - r.left)
  const right = Math.max(0, r.right - origin.right)
  const bottom = Math.max(0, r.bottom - origin.bottom)
  return `inset(${top}px ${right}px ${bottom}px ${left}px round 1.5rem)`
}

// 카드 제목(h)이 목록의 과목명(from) 자리에서 출발하도록 하는 transform
function flight(h, from) {
  if (!from) return null
  h.getAnimations().forEach((a) => a.cancel()) // 진행 중인 이동이 측정을 흐리지 않게
  const to = h.getBoundingClientRect()
  const k = from.height / to.height
  const dx = from.left - to.left
  const dy = from.top + from.height / 2 - (to.top + to.height / 2)
  h.style.transformOrigin = 'left center'
  return `translate(${dx}px, ${dy}px) scale(${k})`
}

const fullName = (s) => `${Math.floor(s / 2) + 1}학년 ${(s % 2) + 1}학기`

export default function SemesterDetail({ s, labels, current, rows, past, selected, ncs, closing, bugiWalking, getOrigin, getNameRect, onPick, onToggle, onBack, onClosed, onHoverUnits }) {
  const root = useRef(null)
  const [mode, setMode] = useState('fly') // fly: 과목명이 날아와 카드가 된다 / slide: 학기를 바꿀 때
  const [settled, setSettled] = useState(false) // 다 열린 뒤에는 배경을 걷어 부기가 카드 틀과 글자 사이에 끼어들 수 있게 한다
  // 부기는 걸어가는 동안 카드 앞에 있다가, 도착하고 1초 쉰 뒤에 카드 뒤로 숨는다
  const [behind, setBehind] = useState(false)
  useEffect(() => {
    if (bugiWalking) return setBehind(false)
    const id = setTimeout(() => setBehind(true), 1000)
    return () => clearTimeout(id)
  }, [bugiWalking])
  const prev = useRef(s)
  const dir = s >= prev.current ? 1 : -1
  useEffect(() => {
    prev.current = s
  }, [s])

  // 열기: 카드 크기의 창이 커지면서 영역을 채운다
  useLayoutEffect(() => {
    const el = root.current
    const origin = getOrigin(s)
    if (!origin || reduce()) return setSettled(true)
    const open = el.animate([{ clipPath: windowFrom(el, origin) }, { clipPath: 'inset(0px 0px 0px 0px round 0rem)' }], { duration: 650, easing: EASE })
    open.onfinish = () => setSettled(true)
    // 목록의 과목명이 각자 카드 제목 자리로 날아간다
    el.querySelectorAll('.d-card h3').forEach((h, i) => {
      const f = flight(h, getNameRect(s, i))
      if (f) h.animate([{ transform: f }, { transform: 'none' }], { duration: 700, delay: i * 35, easing: EASE, fill: 'backwards' })
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // 닫기: 반대로 접혀서 원래 카드 자리로 돌아간다
  useEffect(() => {
    if (!closing) return
    setSettled(false)
    const el = root.current
    const origin = getOrigin(s)
    if (!origin || reduce()) return onClosed()
    const a = el.animate([{ clipPath: 'inset(0px 0px 0px 0px round 0rem)' }, { clipPath: windowFrom(el, origin) }], { duration: 480, easing: 'cubic-bezier(.65, 0, .35, 1)', fill: 'forwards' })
    // 내용은 먼저 사라진다
    el.querySelectorAll('.d-fade, .d-bg, .d-card > :not(.d-top):not(.d-bg), .d-top > :not(h3)').forEach((n) => n.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: 'ease-out', fill: 'forwards' }))
    // 과목명은 다시 목록 자리로 돌아간다
    el.querySelectorAll('.d-card h3').forEach((h, i) => {
      const f = flight(h, getNameRect(s, i))
      if (f) h.animate([{ transform: 'none' }, { transform: f }], { duration: 480, easing: 'cubic-bezier(.65, 0, .35, 1)', fill: 'forwards' })
    })
    a.onfinish = onClosed
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [closing])

  // 이 과목으로 채울 수 있는 역량: 선택한 직업의 역량(mine)을 먼저, 최대 3개
  const myUnits = new Map((ncs ?? []).map((u) => [u.name, u]))
  const unitsOf = (c) => {
    const list = c.units
      ? c.units.map((u) => ({ name: u.name, mine: u.inJob, courses: myUnits.get(u.name)?.courses ?? [] })) // 서버 데이터
      : courseUnits(c.name).map((u) => (myUnits.has(u.name) ? { ...myUnits.get(u.name), mine: true } : { ...u, mine: false })) // 정적 데이터
    return list.sort((a, b) => b.mine - a.mine).slice(0, 3)
  }
  // 목록이 스크롤 영역 안이라 툴팁은 fixed로 띄우고, 마우스를 올린 줄 위치에 맞춰 배치한다
  const placeTip = (e) => {
    const li = e.currentTarget
    const tip = li.querySelector('.tip')
    if (!tip) return
    const r = li.getBoundingClientRect()
    const w = tip.offsetWidth
    const left = Math.max(8, Math.min(r.left - 8, window.innerWidth - w - 8))
    tip.style.setProperty('--tx', `${left}px`)
    tip.style.setProperty('--tb', `${window.innerHeight - r.top + 12}px`)
    tip.style.setProperty('--ax', `${Math.max(16, r.left + 24 - left)}px`)
  }

  return (
    <div className={`detail ${mode}${settled ? ' settled' : ''}${behind ? ' behind' : ''}`} ref={root} style={{ '--dir': dir }}>
      <div className="d-head d-fade">
        <h2 key={s} className="d-sem">
          {fullName(s)}
        </h2>
        {s === current && <span className="d-now">현재 학기</span>}
        <nav className="d-pills" aria-label="학기 선택">
          {labels.map((l, i) => (
            <button key={l} className={i === s ? 'on' : ''} aria-current={i === s} onClick={() => (setMode('slide'), onPick(i))}>
              {l}
            </button>
          ))}
        </nav>
      </div>

      <div className={`d-grid ${mode}`} key={s}>
        {rows.map((c, i) => {
          const on = !past && selected.has(c.name)
          const units = unitsOf(c) // 서버 데이터면 c.units, 아니면 정적 데이터
          const type = c.displayType ?? courseType(c)
          // 카드에 마우스를 올리면 오른쪽 패널에서 이 과목이 채우는 역량 줄을 강조한다
          const hover = () => onHoverUnits?.(units.filter((u) => u.mine).map((u) => u.name))
          const leave = () => onHoverUnits?.(null)
          return (
            <article
              key={c.name}
              className={`d-card${past ? ' past' : ''}${on ? ' on' : ''}`}
              style={{ '--i': i }}
              tabIndex={past ? undefined : 0}
              role={past ? undefined : 'button'}
              aria-pressed={past ? undefined : on}
              onClick={past ? undefined : () => onToggle(c.name)}
              onKeyDown={past ? undefined : (e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onToggle(c.name))}
              onMouseEnter={hover}
              onMouseLeave={leave}
              onFocus={hover}
              onBlur={leave}
            >
              <i className="d-bg" />
              <div className="d-top">
                <h3>{c.name}</h3>
                <span className={`d-type ${type}`}>{TYPE_LABEL[type]}</span>
                <span className="d-mark">{past ? '이수 완료' : on ? '✓' : '+'}</span>
              </div>
              <p className="d-desc">{c.description ?? COURSE_DESC[c.name]}</p>
              <div className="d-rel">
                <h4>채울 수 있는 역량</h4>
                {units.length ? (
                  <ul>
                    {units.map((u) => (
                      <li key={u.name} className={u.mine ? 'mine' : 'other'} onMouseEnter={placeTip}>
                        <span className="u-name">{u.name}</span>
                        <div className="tip" role="tooltip">
                          <b>{u.name}</b>
                          <p>{unitDesc(u.name)}</p>
                          <small>이 로드맵에서 관련 과목 {u.courses.length}개</small>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="none">연결된 역량 없음</p>
                )}
              </div>
            </article>
          )
        })}
      </div>
    </div>
  )
}
