import { useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { hasKind, kindFilters, kindLabels, toCoursePlan } from './coursePlan.js'
import { KindFilter, SectionHead, TipBox, useTip } from './sectionParts.jsx'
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
  const [focus, setFocus] = useState(null) // 고른 이수구분. 해당 과목만 그 구분의 색으로 칠한다
  const [tip, tipProps] = useTip()
  const all = semesters.flatMap((s) => s.courses)

  return (
    <section className="course-map" aria-labelledby="cr-title">
      <SectionHead
        id="cr-title"
        title="교과 로드맵"
        filter={<KindFilter label="이수구분" items={filters.map((f) => ({ ...f, disabled: !all.some((c) => hasKind(c, f.key)) }))} focus={focus} onFocus={setFocus} />}
      >
        <ul className="cr-legend" aria-label="색 설명">
          {LEGEND.map(([state, label]) => (
            <li key={state} className={state}>
              {label}
            </li>
          ))}
        </ul>
      </SectionHead>
      <div className={`cr-box${focus ? ` focusing k-${focus}` : ''}`}>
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
                    <li
                      key={`${c.code}-${i}`}
                      className={`${c.state}${focus && hasKind(c, focus) ? ' hit' : ''}`}
                      tabIndex={0}
                      {...tipProps(c)}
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
      {tip && createPortal(<TipBox at={tip.at} title={tip.item.name} facts={factsOf(tip.item, tracks)} text={tip.item.description} />, document.body)}
    </section>
  )
}

const factsOf = (course, tracks) =>
  [
    ...kindLabels(course.kinds, tracks).map((k) => ({ text: k.label, kind: k.key })),
    course.credits && { text: `${course.credits}학점` },
    course.inProgress && { text: '수강 중' },
  ].filter(Boolean)
