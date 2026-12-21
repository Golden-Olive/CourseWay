import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import Kind from './Kind.jsx'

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

export default function SemesterDetail({ s, labels, current, rows, past, selected, ncs, closing, getOrigin, getNameRect, onPick, onToggle, onBack, onClosed, onHoverUnits }) {
  const root = useRef(null)
  const [mode, setMode] = useState('fly') // fly: 과목명이 날아와 카드가 된다 / slide: 학기를 바꿀 때
  const [settled, setSettled] = useState(false) // 다 열린 뒤에는 상세의 흰 배경을 걷는다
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
    // 학기 카드 목록의 과목명이 각자 상세 목록의 과목명 자리로 날아간다
    el.querySelectorAll('.ds-list .nm').forEach((h, i) => {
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
    el.querySelectorAll('.d-fade, .ds-view, .ds-list h3, .ds-list li > :not(.nm)').forEach((n) => n.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: 'ease-out', fill: 'forwards' }))
    // 과목명은 다시 목록 자리로 돌아간다
    el.querySelectorAll('.ds-list .nm').forEach((h, i) => {
      const f = flight(h, getNameRect(s, i))
      if (f) h.animate([{ transform: 'none' }, { transform: f }], { duration: 480, easing: 'cubic-bezier(.65, 0, .35, 1)', fill: 'forwards' })
    })
    a.onfinish = onClosed
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [closing])

  // 이 과목으로 채울 수 있는 역량: 선택한 직업의 역량(mine)을 먼저, 최대 3개
  const myUnits = new Map((ncs ?? []).map((u) => [u.name, u]))
  // 서버(GET /roadmap/semester)에서 받은 c.units: 이 과목이 관련된 직무. 아직 못 받았거나 이미 들은 학기면 빈 목록.
  const unitsOf = (c) => (c.units ?? []).map((u) => ({ name: u.name, ncsUnits: u.units, mine: u.inJob, courses: myUnits.get(u.name)?.courses ?? [] }))
  return (
    <div className={`detail ${mode}${settled ? ' settled' : ''}`} ref={root} style={{ '--dir': dir }}>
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

      <SemesterSplit key={s} mode={mode} rows={rows} past={past} selected={selected} unitsOf={unitsOf} onToggle={onToggle} onHoverUnits={onHoverUnits} />
    </div>
  )
}

// 학기 상세 본문: 직업 선택 창처럼 왼쪽에 이 학기 과목 목록, 오른쪽에 고른 과목의 설명과 채울 수 있는 직무 역량.
// 왼쪽 체크박스·오른쪽 버튼으로 로드맵에 담거나 뺀다(이미 들은 학기는 보기만). 고른 과목이 채우는 내 직업 역량은 오른쪽 패널에서 강조한다.
function SemesterSplit({ mode, rows, past, selected, unitsOf, onToggle, onHoverUnits }) {
  const [cur, setCur] = useState(0)
  const c = rows[Math.min(cur, rows.length - 1)]
  const units = c ? unitsOf(c) : []
  const shown = units.slice(0, 4) // 직무 역량은 한 줄 4개까지만 (내 직업 역량이 앞에 온다)
  const mineKey = units.filter((u) => u.mine).map((u) => u.name).join('|')
  useEffect(() => {
    onHoverUnits?.(mineKey ? mineKey.split('|') : null)
  }, [mineKey]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => onHoverUnits?.(null), []) // eslint-disable-line react-hooks/exhaustive-deps
  const credits = rows.reduce((a, r) => a + (r.credits ?? 0), 0)
  const inPlan = (name) => !past && selected.has(name)
  // 위·아래 화살표로 목록 이동
  const onKey = (e, i) => {
    const next = e.key === 'ArrowDown' ? i + 1 : e.key === 'ArrowUp' ? i - 1 : null
    if (next === null || next < 0 || next >= rows.length) return
    e.preventDefault()
    setCur(next)
    e.currentTarget.parentElement.children[next]?.focus()
  }

  return (
    <div className={`d-split ${mode}`}>
      <div className="ds-list">
        <h3>
          과목 <b>{rows.length}</b>
          <span>{past ? `이수 ${credits}학점` : `담은 과목 ${rows.filter((r) => selected.has(r.name)).length}개`}</span>
        </h3>
        <ul role="listbox" aria-label="이 학기 과목">
          {rows.map((r, i) => (
            <li
              key={r.name}
              role="option"
              aria-selected={r === c}
              tabIndex={r === c ? 0 : -1}
              className={r === c ? 'on' : undefined}
              onClick={() => setCur(i)}
              onKeyDown={(e) => onKey(e, i)}
            >
              {!past && (
                <button
                  type="button"
                  className={`ck${selected.has(r.name) ? ' y' : ''}`}
                  aria-label={`${r.name} ${selected.has(r.name) ? '로드맵에서 빼기' : '로드맵에 담기'}`}
                  aria-pressed={selected.has(r.name)}
                  onClick={(e) => (e.stopPropagation(), onToggle(r.name))}
                />
              )}
              <span className="nm">{r.name}</span>
              {(r.kinds ?? []).length > 0 && <span className="tgs">{r.kinds.map((k, j) => <Kind key={j} {...k} />)}</span>}
              <svg className="chev" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M9 6l6 6-6 6" />
              </svg>
            </li>
          ))}
        </ul>
      </div>
      {c && (
        <div className="ds-view" key={c.name}>
          <div className="ds-meta">
            {(c.kinds ?? []).length > 0 && <span className="tgs">{c.kinds.map((k, j) => <Kind key={j} {...k} />)}</span>}
            {c.credits != null && <span className="cr">{c.credits}학점</span>}
          </div>
          <div className="ds-title">
            <h3>{c.name}</h3>
            {past ? (
              <span className="ds-done">이수 완료</span>
            ) : (
              <button type="button" className={`ds-add${inPlan(c.name) ? ' on' : ''}`} aria-pressed={inPlan(c.name)} onClick={() => onToggle(c.name)}>
                {inPlan(c.name) ? '✓ 로드맵에 담김' : '+ 로드맵에 담기'}
              </button>
            )}
          </div>
          <h4 className="ds-h">과목 설명</h4>
          <p className="ds-desc">{c.description || '등록된 과목 설명이 없어요.'}</p>
          <h4 className="ds-h">
            채울 수 있는 직무 역량 {shown.length > 0 && <b>{shown.length}</b>}
          </h4>
          {shown.length ? (
            <ul className="ds-units">
              {shown.map((u) => (
                <li key={u.name} className={u.mine ? 'mine' : 'other'}>
                  <div className="un">{u.name}</div>
                  {u.ncsUnits.length > 0 && (
                    <p>
                      {u.ncsUnits.map((x) => (
                        <em key={x}>{x}</em>
                      ))}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="ds-none">이 과목과 연결된 직무 역량이 없어요</p>
          )}
        </div>
      )}
    </div>
  )
}
