import { useState } from 'react'
import catalog from '../data/catalog.json'
import { findJob } from '../data/jobs.js'
import { loadPlan, savePlan } from '../plan.js'
import JobPicker from './JobPicker.jsx'
import RoadBar from './RoadBar.jsx'

const LABELS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2', '4-1', '4-2']
const GRADUATION = 130
const requiredByName = new Map(catalog.flat().map((c) => [c.name, c.required]))
const creditsByName = new Map(catalog.flat().map((c) => [c.name, c.credits]))

export default function RoadmapPage({ user }) {
  const [plan, setPlan] = useState(() => loadPlan(user.studentId))
  const [picking, setPicking] = useState(() => !loadPlan(user.studentId).jobId)
  const [saved, setSaved] = useState(false)

  const found = plan.jobId ? findJob(plan.jobId) : null
  const job = found?.job ?? null

  // 현재 학기 번호(0~7). 이보다 앞선 학기는 이미 들은 학기라 바꿀 수 없다.
  const current = ((user.grade ?? 1) - 1) * 2 + ((user.semester ?? 1) - 1)
  const completed = user.completedCourses ?? []
  const completedNames = new Set(completed.map((c) => c.name))
  const selected = new Set(plan.selected)
  const taken = new Set([...completedNames, ...selected])

  function update(next) {
    setPlan(next)
    savePlan(user.studentId, next)
    setSaved(true)
  }
  const pickJob = (jobId) => {
    update({ ...plan, jobId })
    setPicking(false)
  }
  const toggle = (name) =>
    update({ ...plan, selected: selected.has(name) ? plan.selected.filter((n) => n !== name) : [...plan.selected, name] })

  const rowsOf = (s) =>
    s < current
      ? completed.filter((c) => c.semester === LABELS[s]).map((c) => ({ name: c.name, credits: c.credits, required: requiredByName.get(c.name) }))
      : catalog[s]
  const semCredits = (s) =>
    s < current ? rowsOf(s).reduce((a, c) => a + c.credits, 0) : rowsOf(s).filter((c) => selected.has(c.name)).reduce((a, c) => a + c.credits, 0)

  const totalCredits = completed.reduce((a, c) => a + c.credits, 0) + [...selected].reduce((a, n) => a + (creditsByName.get(n) ?? 0), 0)
  const ncs = job?.ncs?.map((u) => ({ ...u, got: Math.min(u.courses.filter((n) => taken.has(n)).length, u.need) }))
  const ncsGot = ncs?.reduce((a, u) => a + u.got, 0) ?? 0
  const ncsNeed = ncs?.reduce((a, u) => a + u.need, 0) ?? 0

  return (
    <main className="roadmap">
      <div className="rm-title">
        <h1>{job ? job.name : '직업을 선택해 주세요'}</h1>
        <button className="pill" onClick={() => setPicking(true)}>
          {job ? '직업 바꾸기' : '직업 선택하기'}
        </button>
        {job && saved && <span className="saved">자동 저장됨</span>}
      </div>

      {job && (
        <div className="rm-body">
          <div className="semesters">
            {LABELS.map((label, s) => {
              const past = s < current
              return (
                <section key={label} className={`sem${past ? ' past' : ''}${s === current ? ' now' : ''}`}>
                  <header>
                    <h2>{label}</h2>
                    {s === current && <span className="badge">현재 학기</span>}
                    {past && <span className="lock">이수 완료</span>}
                    <em>{semCredits(s)}학점</em>
                  </header>
                  <ul>
                    {rowsOf(s).map((c) => (
                      <li key={c.name}>
                        {past ? (
                          <span className="course done">{c.name}</span>
                        ) : (
                          <button className={selected.has(c.name) ? 'course on' : 'course'} aria-pressed={selected.has(c.name)} onClick={() => toggle(c.name)}>
                            {c.name}
                            {c.required && <u>필수</u>}
                            {!selected.has(c.name) && <i>+</i>}
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                </section>
              )
            })}
          </div>

          <aside className="panel">
            <h3>추천 트랙</h3>
            {job.tracks.length ? (
              <ul className="tracks">
                {job.tracks.map((t) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">준비 중이에요</p>
            )}
            <hr />
            <h3>졸업학점</h3>
            <p className="big">
              {totalCredits}
              <span> / {GRADUATION}</span>
            </p>
            <div className="bar">
              <u style={{ width: `${Math.min(100, (totalCredits / GRADUATION) * 100)}%` }} />
            </div>
            {totalCredits < GRADUATION && <p className="short">{GRADUATION - totalCredits}학점 부족</p>}
            <hr />
            <h3>직무역량 · NCS</h3>
            {ncs ? (
              <>
                <p className="big">
                  {ncsGot}
                  <span> / {ncsNeed}</span>
                </p>
                {ncs.map((u) => (
                  <div key={u.name} className="unit">
                    <p>
                      {u.name}
                      <s>
                        {u.got}/{u.need}
                      </s>
                    </p>
                    <div className="bar small">
                      <u style={{ width: `${(u.got / u.need) * 100}%` }} />
                    </div>
                  </div>
                ))}
              </>
            ) : (
              <p className="muted">이 직업의 직무역량 데이터는 준비 중이에요</p>
            )}
          </aside>
        </div>
      )}

      {!job && <div className="rm-empty" />}
      <RoadBar labels={LABELS} current={current} goal={job ? job.name : '목표 직업'} />
      {picking && <JobPicker currentJobId={plan.jobId} onPick={pickJob} onClose={() => setPicking(false)} />}
    </main>
  )
}
