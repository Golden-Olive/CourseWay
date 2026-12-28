import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { hasKind, kindFilters, kindLabels, toCoursePlan } from './coursePlan.js'
import currentBadge from './currentSemester.svg'

const LEGEND = [
  ['done', '추천 · 이수'],
  ['todo', '추천 · 이수 전'],
  ['extra', '추천 외 · 이수'],
]

const NO_BREAK_HYPHEN = '\u2060-\u2060' // 'K-pop'이 붙임표에서 줄이 나뉘지 않게 한다

// 교과 로드맵: 큰 상자 하나에 8개 학기를 한 줄로 놓고, 학년 사이에만 구분선을 둔다
//   data: 서버 응답 { road, jobSets }, tracks: 고른 순서의 트랙, records: 수강 기록(비로그인이면 빈 배열)
//   current: 현재 학기 '3-1'. 비로그인이거나 모두 이수했으면 null
export default function CourseRoadmap({ data, tracks, records, current }) {
  const semesters = useMemo(() => toCoursePlan(data, tracks, records), [data, tracks, records])
  const filters = kindFilters(tracks)
  const [open, setOpen] = useState(false) // 이수구분 목록을 펼쳤는가
  const [focus, setFocus] = useState(null) // 고른 이수구분. 해당 과목만 그 구분의 색으로 칠한다
  const [tip, setTip] = useState(null) // 설명을 띄운 과목 { course, at: 과목 칸의 위치 }

  useEffect(() => {
    if (!focus) return
    const onKey = (e) => e.key === 'Escape' && setFocus(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [focus])
  // 스크롤하면 설명이 과목에서 떨어지므로 닫는다
  useEffect(() => {
    if (!tip) return
    const close = () => setTip(null)
    window.addEventListener('scroll', close, true)
    return () => window.removeEventListener('scroll', close, true)
  }, [tip])

  const toggleOpen = () => {
    setOpen(!open)
    setFocus(null)
  }
  const showTip = (course, el) => setTip({ course, at: el.getBoundingClientRect() })
  const all = semesters.flatMap((s) => s.courses)

  return (
    <section className="course-map" aria-labelledby="cr-title">
      <div className="cr-head">
        <h1 id="cr-title">교과 로드맵</h1>
        <button type="button" className={`cr-kinds-toggle${open ? ' open' : ''}`} aria-expanded={open} aria-controls="cr-kinds" onClick={toggleOpen}>
          이수구분 보기
          <svg viewBox="0 0 6 10" aria-hidden="true">
            <path d="M1 1l4 4-4 4" />
          </svg>
        </button>
        {open && (
          <div id="cr-kinds" className={`cr-kinds${focus ? ' picking' : ''}`} role="group" aria-label="이수구분">
            {filters.map((f) => (
              <button
                key={f.key}
                type="button"
                className={`k-${f.key}${focus === f.key ? ' on' : ''}`}
                aria-pressed={focus === f.key}
                disabled={!all.some((c) => hasKind(c, f.key))}
                onClick={() => setFocus(focus === f.key ? null : f.key)}
              >
                {f.label}
              </button>
            ))}
          </div>
        )}
        <ul className="cr-legend" aria-label="색 설명">
          {LEGEND.map(([state, label]) => (
            <li key={state} className={state}>
              {label}
            </li>
          ))}
        </ul>
      </div>
      <div className={`cr-box${focus ? ` focusing k-${focus}` : ''}`}>
        {[0, 2, 4, 6].map((y) => (
          <div key={y} className="cr-year">
            {semesters.slice(y, y + 2).map((s) => (
              <section key={s.label} aria-label={`${s.label} 학기`}>
                <h2>
                  {s.label}
                  {s.label === current && <img src={currentBadge} alt="현학기" />}
                </h2>
                <ul>
                  {s.courses.map((c, i) => (
                    <li
                      key={`${c.code}-${i}`}
                      className={`${c.state}${focus && hasKind(c, focus) ? ' hit' : ''}`}
                      tabIndex={0}
                      onMouseEnter={(e) => showTip(c, e.currentTarget)}
                      onMouseLeave={() => setTip(null)}
                      onFocus={(e) => showTip(c, e.currentTarget)}
                      onBlur={() => setTip(null)}
                    >
                      <span>{c.name.replaceAll('-', NO_BREAK_HYPHEN)}</span>
                      <em className="sr-only">{LEGEND.find(([state]) => state === c.state)[1]}</em>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        ))}
      </div>
      {tip && createPortal(<CourseTip course={tip.course} at={tip.at} tracks={tracks} />, document.body)}
    </section>
  )
}

const LONG = 180 // 설명이 이보다 길면 상자를 넓혀 높이를 줄인다

// 과목 설명. 글을 자르지 않고 상자를 글 길이에 맞춘다.
//   자리: 과목 아래 → 위 → (둘 다 모자라면) 옆. 화면 밖으로 나가지 않게 한다
function CourseTip({ course, at, tracks }) {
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
  }, [course, at])

  const facts = [
    ...kindLabels(course.kinds, tracks).map((k) => ({ text: k.label, kind: k.key })),
    course.credits && { text: `${course.credits}학점` },
    course.inProgress && { text: '수강 중' },
  ].filter(Boolean)
  return (
    <div ref={box} className={`cr-tip${course.description.length > LONG ? ' long' : ''}`} role="tooltip" style={pos ?? { left: 0, top: 0, visibility: 'hidden' }}>
      <b>{course.name}</b>
      <small>
        {facts.map((f, i) => (
          <span key={f.text}>
            {i > 0 && ' · '}
            <span className={f.kind ? `kind k-${f.kind}` : undefined}>{f.text}</span>
          </span>
        ))}
      </small>
      {course.description && <p>{course.description}</p>}
    </div>
  )
}
