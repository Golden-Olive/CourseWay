// 접힌 선택창 오른쪽의 취득학점·비교과 점수. 계산은 상상로드(RoadmapPage)와 같다

const GRADUATION = 130 // 졸업 학점
const POINT_GOAL = 800 // 서버가 목표 점수를 주지 않을 때

// 취득학점: 이수한 학점 + 로드맵에 담은 학점(수강 중인 과목 포함)
//   courses: 화면에 놓인 과목(toCoursePlan), codes: 고른 추천 과목의 학수번호. null이면 전체 선택
export function creditsOf(records, courses, codes) {
  const sum = (list) => list.reduce((a, c) => a + (c.credits ?? 0), 0)
  const done = sum(records.filter((r) => !r.inProgress))
  const planned = sum(records.filter((r) => r.inProgress)) + sum(courses.filter((c) => c.state === 'todo' && (!codes || codes.includes(c.code))))
  return { done, total: done + planned, goal: GRADUATION }
}

export const pointsOf = (extra) => ({ done: extra.total ?? 0, total: extra.total ?? 0, goal: extra.goal || POINT_GOAL, count: extra.doneCount ?? 0 })

// credits: creditsOf의 값, points: pointsOf의 값. 아직 모르면 null이고, points가 undefined면(비로그인) 넣지 않는다
export default function ProgressSummary({ credits, points }) {
  return (
    <div className="cp-progress">
      <Meter label="취득 예정 학점" value={credits} unit="학점" note={credits && `이수 ${credits.done}학점 + 담은 과목 ${credits.total - credits.done}학점`} />
      {points !== undefined && <Meter label="비교과 점수" value={points} unit="점" note={points && `이수한 비교과 ${points.count}개`} />}
    </div>
  )
}

// 막대의 기본 길이가 기준(goal)이다. 기준을 넘으면 넘은 비율만큼 길어지고, 기준 자리에 흰 눈금을 남긴다
function Meter({ label, value, unit, note }) {
  const { done, total, goal } = value ?? { done: 0, total: 0, goal: 1 }
  const full = Math.max(total, goal)
  const pct = (v) => `${(v / full) * 100}%`
  const over = total - goal
  return (
    <p className="cp-meter" style={{ '--ratio': full / goal }} title={value ? `${note}${over > 0 ? ` · 기준보다 ${over}${unit} 초과` : ''}` : undefined}>
      {label}
      <i aria-hidden="true">
        <i className="plan" style={{ width: pct(total) }} />
        <i style={{ width: pct(done) }} />
        {over > 0 && <i className="goal" style={{ left: pct(goal) }} />}
      </i>
      <span>
        <b>{value ? total : '–'}</b>
        {value && ` / ${goal}`}
      </span>
    </p>
  )
}
