import { useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { hasKind, kindFilters, kindLabels, toCoursePlan } from './coursePlan.js'
import { KindFilter, SectionHead, TipBox, useDraw, useTip } from './sectionParts.jsx'
import currentBadge from './currentSemester.svg'

const LEGEND = [
  ['done', '추천 · 이수'],
  ['todo', '추천 · 이수 전'],
  ['extra', '추천 외 · 이수'],
]

const NO_BREAK_HYPHEN = '\u2060-\u2060' // 'K-pop'이 붙임표에서 줄이 나뉘지 않게 한다

// 진로로드맵: 큰 상자 하나에 8개 학기를 한 줄로 놓고, 학년 사이에만 구분선을 둔다. 위는 과목, 아래는 이수한 비교과
//   data: 서버 응답 { road, jobSets }, tracks: 고른 순서의 트랙, records: 수강 기록(비로그인이면 빈 배열)
//   current: 현재 학기 '3-1'. 비로그인이거나 모두 이수했으면 null
//   picked: 고른 과목(useMyCourses). 준비되면 '추천 · 이수 전' 과목을 눌러 빼거나 다시 담는다. 비로그인이면 null
//   children: 과목 아래에 이어 놓을 것(TakenPrograms)
export default function CourseRoadmap({ data, tracks, records, current, picked, children }) {
  const semesters = useMemo(() => toCoursePlan(data, tracks, records), [data, tracks, records])
  const filters = kindFilters(tracks)
  const [focus, setFocus] = useState(null) // 고른 이수구분. 해당 과목만 그 구분의 색으로 칠한다
  const [tip, tipProps] = useTip()
  const root = useDraw()
  const all = semesters.flatMap((s) => s.courses)
  const recommended = useMemo(() => [...new Set(data.road.semesters.flatMap((s) => s.courses.map((c) => c.code)))], [data])
  const canPick = picked?.status === 'ready'
  const chosen = canPick && picked.codes ? new Set(picked.codes) : null // null이면 전체 선택
  const isOff = (c) => c.state === 'todo' && !!chosen && !chosen.has(c.code)
  const toggle = (code) => {
    const next = new Set(chosen ?? recommended)
    if (!next.delete(code)) next.add(code)
    picked.change(recommended.every((v) => next.has(v)) ? null : [...next]) // 모두 담으면 '고친 적 없음'으로 되돌린다
  }

  return (
    <section ref={root} className="course-map" aria-labelledby="cr-title">
      <SectionHead
        id="cr-title"
        title="진로로드맵"
        filter={<KindFilter label="이수구분" items={filters.map((f) => ({ ...f, disabled: !all.some((c) => hasKind(c, f.key)) }))} focus={focus} onFocus={setFocus} />}
      >
        <ul className="cr-legend" aria-label="색 설명">
          {LEGEND.map(([state, label]) => (
            <li key={state} className={state}>
              {label}
            </li>
          ))}
          {all.some(isOff) && <li className="off">뺀 과목</li>}
        </ul>
      </SectionHead>
      <div className="cr-box">
        <div className={`cr-grid${focus ? ` focusing k-${focus}` : ''}`}>
          {[0, 2, 4, 6].map((y) => (
            <div key={y} className="cr-year">
              {semesters.slice(y, y + 2).map((s) => (
                <section key={s.label} aria-label={`${s.label} 학기`}>
                  <h3>
                    {s.label}
                    {s.label === current && <img src={currentBadge} alt="현학기" />}
                  </h3>
                  <ul>
                    {s.courses.map((c, i) => (
                      <li key={`${c.code}-${i}`} className={`${c.state}${isOff(c) ? ' off' : ''}${focus && hasKind(c, focus) ? ' hit' : ''}`}>
                        <CourseCell course={c} off={isOff(c)} onToggle={canPick && c.state === 'todo' ? () => toggle(c.code) : null} tip={tipProps(c)} />
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          ))}
        </div>
        {children}
      </div>
      {tip &&
        createPortal(
          <TipBox at={tip.at} title={tip.item.name} facts={factsOf(tip.item, tracks)} text={tip.item.description}>
            {canPick && tip.item.state === 'todo' && <strong>{isOff(tip.item) ? '로드맵에 다시 담기' : '로드맵에서 빼기'}</strong>}
          </TipBox>,
          document.body,
        )}
    </section>
  )
}

// 과목 한 칸. onToggle이 있으면 눌러서 로드맵에서 빼거나 다시 담는다
function CourseCell({ course, off, onToggle, tip }) {
  const inner = (
    <>
      <span>{course.name.replaceAll('-', NO_BREAK_HYPHEN)}</span>
      <em className="sr-only">{off ? '뺀 과목' : LEGEND.find(([state]) => state === course.state)[1]}</em>
    </>
  )
  return onToggle ? (
    <button type="button" aria-pressed={!off} onClick={onToggle} {...tip}>
      {inner}
    </button>
  ) : (
    <div tabIndex={0} {...tip}>
      {inner}
    </div>
  )
}

const factsOf = (course, tracks) =>
  [
    ...kindLabels(course.kinds, tracks).map((k) => ({ text: k.label, kind: k.key })),
    course.credits && { text: `${course.credits}학점` },
    course.inProgress && { text: '수강 중' },
  ].filter(Boolean)
