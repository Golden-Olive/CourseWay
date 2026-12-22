import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { getRoadmap, getRoadmapStatus, getSemester, isBuilding, toCatalog, toNcs, toTracks, toUnits, getFields, toFields, findJobIn, getStudentCourses, toCompleted } from '../features/roadmap/api.js'
import { loadPlan, savePlan } from '../features/roadmap/planStore.js'
import JobPicker from '../features/roadmap/components/JobPicker.jsx'
import RoadBar from '../features/roadmap/components/RoadBar.jsx'
import SemesterDetail from '../features/roadmap/components/SemesterDetail.jsx'
import ModalContainer from '../shared/components/ModalContainer.jsx'
import { byName } from '../shared/sort.js'
import { SITE } from '../shared/config/site.js'
import { saveRoadmapPdf } from '../features/roadmap/exportImage.js'
import { isFilled, isMajor, KIND_RANK, kindsFromCategory } from '../features/roadmap/kinds.js'

const LABELS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2', '4-1', '4-2']
const GRADUATION = 130
const EMPTY_CATALOG = LABELS.map(() => []) // 서버 응답이 없을 때(불러오는 중·실패)
const kindsOf = (c) => c.kinds ?? []

// 숫자가 0(또는 이전 값)에서 목표 값까지 부드럽게 올라간다
function useCountUp(target, ms = 800) {
  const [v, setV] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      from.current = target
      setV(target)
      return
    }
    const start = performance.now()
    const a = from.current
    let raf
    const tick = (t) => {
      const p = Math.min(1, (t - start) / ms)
      const val = Math.round(a + (target - a) * (1 - Math.pow(1 - p, 3)))
      from.current = val
      setV(val)
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, ms])
  return v
}

// 트랙 이름 표시: '웹공학' → '웹공학트랙' (학과·트랙으로 끝나면 그대로)
const trackName = (t) => (/(트랙|학과|학부)$/.test(t) ? t : `${t}트랙`)

// 딱지 하나의 범례 키: t1f(1트랙 전필·전기), t2f, t1o(1트랙 전선), t2o, gp(교필), il(일선)
const kindKey = ({ type, track }) => (track === null ? (type === '교필' ? 'gp' : isMajor(type) ? 'mj' : 'il') : `t${track + 1}${isFilled(type) ? 'f' : 'o'}`)
// 범례 6개 항목: [키, 딱지 글자, 설명]
const LEGEND = [
  ['t1f', '전필', '1트랙 전공필수'], ['t2f', '전필', '2트랙 전공필수'], ['gp', '교필', '교양필수'],
  ['t1o', '전선', '1트랙 전공선택'], ['t2o', '전선', '2트랙 전공선택'], ['il', '일선', '일반선택'],
]

// 과목 나열 순서(KIND_RANK): 전필(전기 포함) → 전선 → 교필 → 그 밖. 트랙마다 다르면 가장 앞선 구분을 따른다.

// 시작 모달에서 고른 직업·트랙 조합을 저장된 계획에 반영한다. 직업이 바뀌면 과목은 다시 전체 선택부터.
//   tracks: 고른 트랙 조합. 서버 로드맵(GET·POST /roadmap)은 아직 직업만 받으므로 과목에는 반영되지 않는다
const withPicked = (plan, picked) => ({
  ...plan,
  ...(picked.jobId !== plan.jobId && { jobId: picked.jobId, selected: [], custom: false }),
  tracks: picked.tracks,
})

export default function RoadmapPage({ user, picked }) {
  // user가 없으면 로그인 없이 쓰는 모드: 1-1부터 4-2까지 모두 고를 수 있고, 저장하지 않고 이미지로만 내보낸다
  const guest = !user
  const [plan, setPlan] = useState(() => {
    const base = guest ? { jobId: null, selected: [] } : loadPlan(user.studentId)
    return picked ? withPicked(base, picked) : base
  })
  useEffect(() => {
    if (picked && !guest) savePlan(user.studentId, plan)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const [picking, setPicking] = useState(() => !plan.jobId)
  const [closeTries, setCloseTries] = useState(0) // 직업 없이 선택 창을 닫으려 한 횟수. 누를 때마다 알림이 다시 흔들린다
  const [saved, setSaved] = useState(false)
  const [legendOpen, setLegendOpen] = useState(true) // 오른쪽 '이수구분 보는 법' 펼침 여부
  const [focusKind, setFocusKind] = useState(null) // 범례에서 고른 구분 키. 그 과목들을 강조한다
  const [focusUnit, setFocusUnit] = useState(null) // 직무역량 목록에서 고른 역량 이름. 그 역량을 채우는 과목들을 강조한다
  // 학기 상세: detail은 펼친 학기 번호(없으면 null), closing은 접히는 중
  const [detail, setDetail] = useState(null)
  const [closing, setClosing] = useState(false)
  const [bugiWalking, setBugiWalking] = useState(false)
  const [hoverUnits, setHoverUnits] = useState(null) // 학기 상세 카드에 올린 과목이 채우는 역량 이름들
  const [api, setApi] = useState(null) // 서버 응답(GET /roadmap?job=). 없거나 실패하면 정적 데이터를 쓴다
  const [loadFailed, setLoadFailed] = useState(false) // 서버에서 로드맵을 받지 못함(서버 꺼짐 등)
  const [building, setBuilding] = useState(null) // 서버가 이 직업을 분석 중이면 'processing', 분석 실패면 'failed'
  const semRefs = useRef([])
  const startClose = () => setClosing(true)
  const openDetail = (s) => {
    setFocusKind(null)
    setFocusUnit(null)
    setClosing(false)
    setDetail(s)
  }
  useEffect(() => {
    if (detail === null) return
    const onKey = (e) => e.key === 'Escape' && startClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [detail])

  useEffect(() => setFocusKind(null), [plan.jobId, legendOpen])
  useEffect(() => setFocusUnit(null), [plan.jobId])
  useEffect(() => {
    if (!focusKind && !focusUnit) return
    const onKey = (e) => {
      if (e.key !== 'Escape') return
      setFocusKind(null)
      setFocusUnit(null)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [focusKind, focusUnit])

  // 직업 선택 화면의 분야·직업 목록: 서버(GET /fields)에서 받는다. 실패하면 빈 목록과 안내 문구.
  const [fields, setFields] = useState(null) // { list, failed }
  useEffect(() => {
    let alive = true
    getFields()
      .then((res) => alive && setFields({ list: toFields(res), failed: res.length === 0 }))
      .catch((e) => {
        console.info('[api] 분야 목록을 불러오지 못함:', e.message)
        if (alive) setFields({ list: [], failed: true })
      })
    return () => {
      alive = false
    }
  }, [])

  // 로그인한 학생의 이수 과목: 서버(POST /students/courses)에서 받는다. 받기 전에는 빈 목록, 실패하면 안내 문구를 띄운다.
  const [completedRes, setCompletedRes] = useState({ list: [], failed: false })
  useEffect(() => {
    if (guest) return
    let alive = true
    getStudentCourses(user.studentId)
      .then((res) => alive && setCompletedRes({ list: toCompleted(res), failed: false }))
      .catch((e) => {
        console.info('[api] 수강 과목을 불러오지 못함:', e.message)
        if (alive) setCompletedRes({ list: [], failed: true })
      })
    return () => {
      alive = false
    }
  }, [guest, user?.studentId])

  const found = plan.jobId ? findJobIn(fields?.list, plan.jobId) : null
  const job = found?.job ?? null
  const field = found?.field ?? null
  // 저장된 직업 id가 서버 목록에 없으면(예전 예시 직업 id) 직업을 다시 고르게 한다
  useEffect(() => {
    if (fields && !fields.failed && plan.jobId && !found) setPicking(true)
  }, [fields]) // eslint-disable-line react-hooks/exhaustive-deps

  // 직업이 정해지면 서버(비로그인 GET /roadmap?job=직업이름, 로그인 POST /roadmap {studentId, job})에서 학기별 과목을 받아 온다.
  // 아직 분석하지 않은 직업이면 서버가 202를 주고 분석을 시작하므로, 끝날 때까지 상태를 3초마다 확인한다(최대 5분).
  // 서버가 꺼져 있으면 과목을 비워 두고 안내 문구를 띄운다.
  useEffect(() => {
    if (!job) return
    let alive = true
    let timer
    const POLL_MS = 3000
    const POLL_MAX = 100
    setApi(null)
    setBuilding(null)
    setLoadFailed(false)
    const load = () =>
      getRoadmap(job.name, guest ? undefined : user.studentId)
        .then((res) => {
          if (!alive) return
          if (isBuilding(res)) {
            setBuilding(res.status === 'failed' ? 'failed' : 'processing')
            if (res.status !== 'failed') poll(0)
          } else {
            setBuilding(null)
            setApi(res)
          }
        })
        .catch((e) => {
          console.info('[api] 로드맵을 불러오지 못함:', e.message)
          if (alive) setLoadFailed(true)
        })
    const poll = (n) => {
      if (n >= POLL_MAX) return
      timer = setTimeout(() => {
        getRoadmapStatus(job.name)
          .then((res) => {
            if (!alive) return
            if (res.status === 'ready') load()
            else if (res.status === 'failed') setBuilding('failed')
            else poll(n + 1)
          })
          .catch(() => alive && poll(n + 1))
      }, POLL_MS)
    }
    load()
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [job?.id, job?.name, guest, user?.studentId])
  const baseCatalog = useMemo(() => (api ? toCatalog(api) : EMPTY_CATALOG), [api])
  const courseByName = useMemo(() => new Map(baseCatalog.flat().map((c) => [c.name, c])), [baseCatalog])
  const creditsByName = useMemo(() => new Map(baseCatalog.flat().map((c) => [c.name, c.credits])), [baseCatalog])
  const tracks = api ? toTracks(api) : [] // 직업 추천 트랙 (앞이 1트랙)
  const jobNcs = api ? toNcs(api) : null

  const [semUnits, setSemUnits] = useState({}) // { '직업id:3-1': Map(과목 이름 → 역량 목록) }

  // 현재 학기 번호(0~7, 4학년 2학기까지 모두 이수했으면 8). 이보다 앞선 학기는 이미 들은 학기라 바꿀 수 없다.
  const current = guest ? -1 : user.finishedAll ? 8 : ((user.grade ?? 1) - 1) * 2 + ((user.semester ?? 1) - 1)
  const completed = guest ? [] : completedRes.list
  const completedNames = new Set(completed.map((c) => c.name))
  const catalog = baseCatalog

  // 학기 상세를 열면 그 학기 과목별 관련 직무(역량)를 서버(GET /roadmap/semester)에서 받는다. 한 번 받은 학기는 다시 받지 않는다.
  useEffect(() => {
    if (detail === null || !job || !api || detail < Math.max(current, 0) || detail > 7) return
    const key = `${job.id}:${LABELS[detail]}`
    if (semUnits[key]) return
    let alive = true
    getSemester(job.name, LABELS[detail])
      .then((res) => alive && setSemUnits((m) => ({ ...m, [key]: toUnits(res) })))
      .catch((e) => console.info('[api] 학기 상세 역량을 불러오지 못함:', e.message))
    return () => {
      alive = false
    }
  }, [detail, job?.id, api]) // eslint-disable-line react-hooks/exhaustive-deps
  // 직무역량별 과목 수를 세려고 8개 학기의 과목별 역량(GET /roadmap/semester)을 모두 받아 둔다. 이미 받은 학기는 건너뛴다.
  useEffect(() => {
    if (!job || !api) return
    let alive = true
    LABELS.forEach((label) => {
      const key = `${job.id}:${label}`
      if (semUnits[key]) return
      getSemester(job.name, label)
        .then((res) => alive && setSemUnits((m) => (m[key] ? m : { ...m, [key]: toUnits(res) })))
        .catch((e) => console.info('[api] 학기 역량을 불러오지 못함:', label, e.message))
    })
    return () => {
      alive = false
    }
  }, [job?.id, api]) // eslint-disable-line react-hooks/exhaustive-deps
  // 남은(고를 수 있는) 모든 학기의 과목. 사용자가 직접 고르기 전(plan.custom이 아니면)에는 전부 선택된 상태로 본다.
  const pickable = catalog.slice(Math.max(current, 0)).flat().map((c) => c.name)
  const selected = new Set(plan.custom ? plan.selected : pickable)
  const taken = new Set([...completedNames, ...selected])

  function update(next) {
    setPlan(next)
    if (!guest) {
      savePlan(user.studentId, next)
      setSaved(true)
    }
  }
  // 이미 고른 직업이 없으면 닫지 않고 직업을 먼저 고르라는 알림을 띄운다
  const closePicker = () => (job ? setPicking(false) : setCloseTries((n) => n + 1))
  const pickJob = (jobId) => {
    if (jobId !== plan.jobId) update({ ...plan, jobId, selected: [], custom: false, tracks: null }) // 직업을 바꾸면 다시 전체 선택부터
    setPicking(false)
  }
  const toggle = (name) =>
    update({ ...plan, custom: true, selected: selected.has(name) ? [...selected].filter((n) => n !== name) : [...selected, name] })

  // 남은 모든 학기의 과목을 한 번에 선택/해제
  const allOn = pickable.every((n) => selected.has(n))
  const toggleAll = () =>
    update({ ...plan, custom: true, selected: allOn ? [...selected].filter((n) => !pickable.includes(n)) : [...new Set([...selected, ...pickable])] })

  const kindRank = (c) => Math.min(9, ...kindsOf(c).map((k) => KIND_RANK[k.type] ?? 9))
  const byKind = (a, b) => kindRank(a) - kindRank(b) || byName(a, b)
  // 이미 들은 학기: 수강 기록(서버). 이수구분은 이 직업 로드맵에 있는 과목이면 서버 값, 없으면 수강 기록의 구분을 쓴다.
  // 남은 학기: 로드맵 과목 + (상세를 열었으면) 과목별 역량
  const rowsOf = (s) =>
    (s < current
      ? completed.filter((c) => c.semester === LABELS[s]).map((c) => {
          const road = courseByName.get(c.name)
          return { name: c.name, credits: c.credits, kinds: road?.kinds?.length ? road.kinds : kindsFromCategory(c.category), description: road?.description }
        })
      : catalog[s].map((c) => ({ ...c, units: job ? semUnits[`${job.id}:${LABELS[s]}`]?.get(c.name) : undefined }))
    ).slice().sort(byKind)
  const semCredits = (s) =>
    s < current ? rowsOf(s).reduce((a, c) => a + (c.credits ?? 0), 0) : rowsOf(s).filter((c) => selected.has(c.name)).reduce((a, c) => a + (c.credits ?? 0), 0)

  const totalCredits = completed.reduce((a, c) => a + c.credits, 0) + [...selected].reduce((a, n) => a + (creditsByName.get(n) ?? 0), 0)
  const ncs = jobNcs?.map((u) => ({ ...u, got: u.got ?? Math.min(u.courses.filter((n) => taken.has(n)).length, u.need) }))
  const ncsGot = ncs?.reduce((a, u) => a + u.got, 0) ?? 0
  const ncsNeed = ncs?.reduce((a, u) => a + u.need, 0) ?? 0
  // 역량 이름 → 그 역량을 채우는 과목 이름들(화면의 8개 학기 카드에 있는 과목만)
  const unitCourses = new Map()
  if (job) {
    LABELS.forEach((label, s) => {
      const units = semUnits[`${job.id}:${label}`]
      if (!units) return
      rowsOf(s).forEach((c) => {
        for (const d of units.get(c.name) ?? []) {
          if (!unitCourses.has(d.name)) unitCourses.set(d.name, new Set())
          unitCourses.get(d.name).add(c.name)
        }
      })
    })
  }
  const focusSet = focusUnit ? unitCourses.get(focusUnit) ?? new Set() : null

  // 내가 이미 가진 트랙(2학년 이상). 직업의 추천 트랙과 겹치면 "내 트랙"으로 표시한다.
  const myTracks = [user?.tracks?.first, user?.tracks?.second].filter(Boolean).map((t) => t.replace(/트랙$/, ''))
  const myLine = myTracks.length ? myTracks.join(', ') : user ? '아직 없어요' : '로그인하면 표시돼요'

  function saveImage() {
    saveRoadmapPdf({
      siteName: SITE.name,
      title: guest ? '나의 상상로드' : `${user.name} 님의 상상로드`,
      jobName: job.name,
      field,
      tracks,
      myLine: user ? myLine : null, // 로그인 없이 만든 이미지에는 내 트랙 줄을 넣지 않는다
      semesters: LABELS.map((label, s) => ({
        label,
        past: s < current,
        credits: semCredits(s),
        courses: rowsOf(s).filter((c) => s < current || selected.has(c.name)), // 이미 들은 학기는 이수한 과목 전부
      })),
      totalCredits,
      graduation: GRADUATION,
      ncs,
      ncsGot,
      ncsNeed,
    })
  }

  const shownCredits = useCountUp(totalCredits)

  return (
    <main className={`roadmap${job ? ' titled' : ''}`}>
      {!job && (
      <div className="rm-title">
        <h1 key={'t-' + (job?.id ?? 'none')}>{job ? job.name : '직업을 선택해 주세요'}</h1>
        <button className="pill" onClick={() => setPicking(true)}>
          {job ? '직업 바꾸기' : '직업 선택하기'}
        </button>
        {job && saved && !guest && <span className="saved">자동 저장됨</span>}
      </div>
      )}

      {job && (
        <div className="rm-body" key={'b-' + job.id}>
          <div className={`rm-left${detail !== null && !closing ? ' open' : ''}`} style={{ '--field': found.field.color, '--field-ink': found.field.ink }}>
          <div className="rm-hellorow">
            <h2 className="rm-hello" key={'h-' + job.id}>{guest ? '나의' : `${user.name} 님의`} 상상로드</h2>
            {(
              <div className="hello-actions">
                {detail === null && (
                  <button className="sel-all" onClick={toggleAll}>
                    {allOn ? '전체 해제' : '과목 전체 선택'}
                  </button>
                )}
              </div>
            )}
            {completedRes.failed && detail === null && (
              <p className="rm-status failed" role="status">
                수강 기록을 불러오지 못했어요. 서버가 켜져 있는지 확인한 뒤 새로 고쳐 주세요.
              </p>
            )}
            {loadFailed && detail === null && (
              <p className="rm-status failed" role="status">
                로드맵을 불러오지 못했어요. 서버가 켜져 있는지 확인한 뒤 새로 고쳐 주세요.
              </p>
            )}
            {building && detail === null && (
              <p className={`rm-status${building === 'failed' ? ' failed' : ''}`} role="status">
                {building === 'failed'
                  ? '이 직업의 로드맵 분석에 실패했어요. 다시 선택하면 다시 시도해요.'
                  : '이 직업의 로드맵을 분석하고 있어요. 끝나면 자동으로 채워져요.'}
              </p>
            )}
            {detail !== null && (
              <button className={`d-back${closing ? ' out' : ''}`} onClick={startClose}>
                <svg viewBox="0 0 10 16" aria-hidden="true">
                  <path d="M8 2 2 8l6 6" />
                </svg>
                전체 학기 보기
              </button>
            )}
            {detail === null && (
              <button className="save-img" onClick={saveImage}>
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 4v11m0 0-4.5-4.5M12 15l4.5-4.5M5 19h14" />
                </svg>
                PDF로 저장
              </button>
            )}
          </div>
          <div className="rm-stage">
          <div className={`semesters plan-b plan-b2${(focusKind || focusUnit) && detail === null ? ` focusing k-${focusKind ?? 'unit'}` : ''}`}>
            {LABELS.map((label, s) => {
              const past = s < current
              return (
                <section
                  key={label}
                  ref={(el) => (semRefs.current[s] = el)}
                  className={`sem${past ? ' past' : ''}${s === current ? ' now' : ''}`}
                  style={{ '--i': s }}
                >
                  <header onClick={() => openDetail(s)} role="button" tabIndex={0} aria-label={`${label} 학기 자세히 보기`} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), openDetail(s))}>
                    <h2>{label}</h2>
                    {s === current && <span className="badge">지금 학기</span>}
                    {past && <span className="lock">이수 완료</span>}
                    {past && <em className="earned">{semCredits(s)}학점</em>}
                  </header>
                  <ul>
                    {rowsOf(s).map((c) => (
                      <li key={c.name} className={(focusKind && kindsOf(c).some((k) => kindKey(k) === focusKind)) || focusSet?.has(c.name) ? 'hit' : undefined}>
                        {past ? (
                          <span className="course done">
                            <span className="cn">{c.name}</span>
                          </span>
                        ) : (
                          <button
                            type="button"
                            className={selected.has(c.name) ? 'course on' : 'course'}
                            aria-pressed={selected.has(c.name)}
                            onClick={(e) => { e.stopPropagation(); toggle(c.name) }}
                            onKeyDown={(e) => e.stopPropagation()}
                          >
                            <span className="cn">{c.name}</span>
                            <i className="ck" aria-hidden="true" />
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                </section>
              )
            })}
          </div>
          {detail !== null && (
            <SemesterDetail
              s={detail}
              labels={LABELS}
              current={current}
              rows={rowsOf(detail)}
              past={detail < current}
              selected={selected}
              ncs={ncs}
              closing={closing}
              bugiWalking={bugiWalking}
              getOrigin={(i) => semRefs.current[i]?.getBoundingClientRect()}
              onHoverUnits={setHoverUnits}
              getNameRect={(i, j) => semRefs.current[i]?.querySelectorAll('li')[j]?.querySelector('.cn')?.getBoundingClientRect()}
              onPick={setDetail}
              onToggle={toggle}
              onBack={startClose}
              onClosed={() => {
                setDetail(null)
                setClosing(false)
              }}
            />
          )}
          </div>
          </div>

          <aside className="panel" style={{ '--field': found.field.color, '--field-ink': found.field.ink }}>
            <section className="job-sec">
              <div className="job-head">
                <h3>선택한 직업</h3>
                <button className="pill sm" onClick={() => setPicking(true)}>
                  직업 바꾸기
                </button>
                {saved && <span className="saved">자동 저장됨</span>}
              </div>
              <p className="job-name" key={'t-' + job.id}><mark>{job.name}</mark></p>
            </section>
            <section>
              <h3>추천 트랙</h3>
              {tracks.length ? (
                <ul className="tracks">
                  {tracks.map((t, i) => (
                    <li key={t} className={`t${i + 1}`}>
                      <i className="dot" aria-hidden="true" />
                      <span className="no">{i + 1}트랙</span>
                      {trackName(t)}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">{api ? '이 직업에 맞는 트랙을 찾지 못했어요' : '준비 중'}</p>
              )}
              <p className="my-tracks"><em>내 트랙</em>{myLine}</p>
            </section>
            <section className="credit-sec">
              <h3>취득 예정 학점</h3>
              <p className="big">
                {shownCredits}
                <span> / {GRADUATION}</span>
              </p>
              <p className="sub">
                이수 <b>{completed.reduce((a, c) => a + c.credits, 0)}학점</b>
                {guest && ' · 로그인하면 반영돼요'}
              </p>
            </section>
            <section className="unit-sec">
              <div className="unit-head">
                <h3>직무역량 · NCS</h3>
                <small>채울 수 있는 과목</small>
              </div>
              {ncs ? (
                <ul className="units">
                  {ncs.map((u) => {
                    const n = unitCourses.get(u.name)?.size ?? 0
                    const on = focusUnit === u.name
                    return (
                      <li key={u.name} className={[on ? 'on' : '', detail !== null && hoverUnits?.includes(u.name) ? 'hl' : ''].join(' ').trim() || undefined}>
                        <span className="un">{u.name}</span>
                        <button
                          type="button"
                          className="cnt"
                          aria-pressed={on}
                          title={`${u.name}을(를) 채우는 과목 강조`}
                          disabled={!n || detail !== null}
                          onClick={() => {
                            setFocusKind(null)
                            setFocusUnit((v) => (v === u.name ? null : u.name))
                          }}
                        >
                          <b>{n}</b>과목
                        </button>
                      </li>
                    )
                  })}
                </ul>
              ) : (
                <p className="muted">이 직업의 직무역량 데이터는 준비 중</p>
              )}
            </section>
            <section className={`legend${legendOpen ? ' open' : ''}`}>
              <button type="button" className="legend-toggle" aria-expanded={legendOpen} onClick={() => setLegendOpen((v) => !v)}>
                <h3>이수구분 보는 법</h3>
                <svg viewBox="0 0 12 8" aria-hidden="true"><path d="M1.5 1.5 6 6l4.5-4.5" /></svg>
              </button>
              {legendOpen && (
                <dl>
                  {[
                    [LEGEND.slice(0, 2), '전공필수'], [LEGEND.slice(2, 3), '교양필수'],
                    [LEGEND.slice(3, 5), '전공선택'], [LEGEND.slice(5, 6), '일반선택'],
                  ].map(([items, label]) => (
                    <Fragment key={label}>
                      <dt>
                        {items.map(([key, text, desc]) => {
                          const cls = key === 'gp' || key === 'il' ? key : `${key.slice(0, 2)} ${key[2]}`
                          const off = key[1] === '2' && tracks.length < 2 // 2트랙이 없는 직업
                          return (
                            <button
                              key={key}
                              type="button"
                              className={`tg ${cls}${focusKind === key ? ' sel' : ''}`}
                              aria-pressed={focusKind === key}
                              title={`${desc} 과목 강조`}
                              disabled={off || detail !== null}
                              onClick={() => {
                                setFocusUnit(null)
                                setFocusKind((v) => (v === key ? null : key))
                              }}
                            >
                              {text}
                            </button>
                          )
                        })}
                      </dt>
                      <dd>{label}</dd>
                    </Fragment>
                  ))}
                </dl>
              )}
            </section>
          </aside>
        </div>
      )}

      {!job && <div className="rm-empty" />}
      <RoadBar key={'r-' + (job?.id ?? 'none')} labels={LABELS} current={current} focus={detail !== null && !closing ? detail : null} onWalk={setBugiWalking} goal={job ? job.name : '목표 직업'} />
      {picking && (
        <ModalContainer onClose={closePicker}>
          <JobPicker fields={fields?.list ?? null} failed={fields?.failed} warn={closeTries} currentJobId={plan.jobId} onPick={pickJob} onClose={closePicker} />
        </ModalContainer>
      )}
    </main>
  )
}
