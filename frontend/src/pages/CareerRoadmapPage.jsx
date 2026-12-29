import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ANALYSIS_FAILED, getStudentCourses, toRecords } from '../features/roadmap/api.js'
import Loading from '../features/roadmap/components/start/Loading.jsx'
import CareerPicker from '../features/career/CareerPicker.jsx'
import CourseRoadmap from '../features/career/CourseRoadmap.jsx'
import ProgressSummary, { creditsOf, pointsOf } from '../features/career/ProgressSummary.jsx'
import { ProgramPicks, TakenPrograms } from '../features/career/ProgramSections.jsx'
import { columnsOf, selectionOf } from '../features/career/columns.js'
import { toCoursePlan } from '../features/career/coursePlan.js'
import { saveCareerPdf } from '../features/career/exportCareer.js'
import { loadRoadmaps, loadView, putFirst, saveRoadmap, saveView } from '../features/career/careerStore.js'
import { itemKey, mergeItems } from '../features/career/myRoadmaps.js'
import useMyCourses from '../features/career/useMyCourses.js'
import useResources from '../features/career/useResources.js'
import { SITE } from '../shared/config/site.js'

const NO_RECORDS = []
const WAIT_MS = 300 // 기다리는 그림이 나타나는 때(career.css의 .career-wait.late)와 같게
const FOLD_MS = 450 // 선택창이 접히고 펼쳐지는 시간(career.css의 320ms)보다 조금 길게
const pathId = (path) => path.join('>')
const stepsOf = (path) => path.map((id, i) => [pathId(path.slice(0, i)), id]) // [앞 단계 경로, 거기서 고른 값]

// 진로로드맵 화면 : 위쪽 선택창에서 직업 + 트랙 조합을 고르면 아래에 진로로드맵(과목 + 이수한 비교과)과 추천 비교과가 차례로 나온다
//   view: 'make'(만들기) | 'list'(보기). 선택창 첫 단과 헤더 메뉴가 같은 값을 쓴다. onView(view): 화면 바꾸기
export default function CareerRoadmapPage({ user, view, onView }) {
  const studentId = user?.studentId ?? null
  const current = user && !user.finishedAll ? `${user.grade ?? 1}-${user.semester ?? 1}` : null
  const { res, load } = useResources()
  const [made, setMade] = useState(() => loadRoadmaps(studentId)) // 이 브라우저에서 만든 로드맵
  const [opened, setOpened] = useState(() => new Set()) // 이번에 열어 서버에 기록된 로드맵(itemKey)
  // 보기에 나올 목록. 로그인했으면 서버 기록, 아니면 이 브라우저의 것
  const mine = res.mine?.status === 'ready' ? res.mine.data : null
  const saved = useMemo(() => (studentId ? { need: 'mine', list: mine ? mergeItems(mine, made, opened) : [] } : { list: made }), [studentId, mine, made, opened])
  const [saveFailed, setSaveFailed] = useState(false)
  // 다른 화면에 갔다 오면 직전에 보던 로드맵을 되살린다. 로드맵까지 나왔던 것이면 선택창은 접은 채로, 맨 위부터 보인다
  const [initial] = useState(() => loadView(view) ?? { path: [view], labels: [] })
  const [path, setPath] = useState(initial.path)
  const [shut, setShut] = useState(!!initial.seen)
  const [target, setTarget] = useState(initial.jobId ?? null) // 검색에서 정해 온 직업(openWithJob). 다 고르거나 직접 고르면 null
  const labelsRef = useRef(initial.labels)
  // 앞 단계 경로 → 거기서 마지막으로 고른 값. 상위를 바꿨다가 돌아오면 아래 선택을 되살린다
  const memory = useRef(new Map(stepsOf(initial.path)))
  useLayoutEffect(() => {
    window.scrollTo(0, 0)
    history.scrollRestoration = 'manual' // 뒤로가기로 왔을 때도 브라우저가 옛 위치로 내리지 않게 한다
    return () => {
      history.scrollRestoration = 'auto'
    }
  }, [])
  const [kept, setKept] = useState(initial) // 되살린 것 { path, seen }

  const { cols, done } = columnsOf(path, res, saved)
  const labels = path.map((id, i) => cols[i]?.rows.find((r) => r.id === id)?.label ?? labelsRef.current[i] ?? '')
  // 보던 로드맵을 되살린 동안에는 자료를 기다리느라 접힘·펼침이 바뀌지 않게 한다. 목록을 받지 못하면 '다시 시도'가 보이게 펼친다
  const restoring = kept.seen && pathId(path) === pathId(kept.path)
  const folded = shut && (done || restoring) && !cols.some((c) => res[c.need]?.status === 'failed')
  const selection = done ? selectionOf(path, cols, res, saved) : null
  const roadName = selection && `road:${selection.set}:${selection.job}`
  const road = roadName ? res[roadName] : null
  const extraName = selection && `extra:${selection.job}`

  // 보이는 단에 필요한 자료를 받는다. 실패한 것은 '다시 시도'를 누를 때만 다시 받는다
  const needs = [...cols.flatMap((c) => [c.need, ...(c.fill ?? [])]), roadName, extraName].filter((name) => name && !res[name]).join('\n')
  useEffect(() => {
    if (needs) needs.split('\n').forEach((name) => load(name).catch(() => {}))
  }, [needs, load])

  // 기억해 둔 경로의 항목이 목록에서 없어졌으면 그 앞 단까지만 남긴다
  const broken = path.findIndex((id, i) => {
    const col = cols[i]
    return col && (!col.need || res[col.need]?.status === 'ready') && !col.rows.some((r) => r.id === id)
  })
  useEffect(() => {
    if (broken >= 0) setPath((p) => p.slice(0, broken))
  }, [broken])

  // 정해 온 직업이 있으면 분야·직업을 고르고, 추천이 오면 1위 트랙 조합까지 고른다
  useEffect(() => {
    if (!target) return
    const last = cols.at(-1)
    if (path.length === 2 && last.rows.length) {
      const field = res.fields.data.find((f) => f.jobs.some((j) => j.id === target))
      if (field) setPath([...path, field.id, target])
      else setTarget(null)
    } else if (path.length === 4 && last.rows.length) {
      setPath([...path, last.rows[0].id])
      setShut(true)
      setTarget(null)
    }
  }, [target, path, cols, res])

  // 아래 선택이 저장돼 있으면 이어 붙인다
  const restore = (from) => {
    const next = [...from]
    for (;;) {
      const col = columnsOf(next, res, saved)
      const id = memory.current.get(pathId(next))
      if (col.done || id === undefined || !col.cols.at(-1).rows.some((r) => r.id === id)) return next
      next.push(id)
    }
  }
  // 만들기 ↔ 보기를 바꾸면 그쪽에서 마지막으로 보던 것을 연다
  const openView = (next) => {
    const last = loadView(next) ?? { path: [next], labels: [] }
    stepsOf(last.path).forEach(([before, id]) => memory.current.set(before, id))
    labelsRef.current = last.labels
    setPath(last.path)
    setKept(last)
    setShut(false)
    window.scrollTo(0, 0)
  }
  const pick = (i, id) => {
    setTarget(null)
    if (i === 0 && id !== view) {
      openView(id)
      return onView(id)
    }
    const before = path.slice(0, i)
    if (path[i] === id) {
      memory.current.delete(pathId(before)) // 고른 것을 다시 누르면 취소
      return setPath(before)
    }
    memory.current.set(pathId(before), id)
    let next = restore([...before, id])
    // 1트랙만 바꾸면 2트랙(학부와 트랙)은 그대로 둔다
    if (path[1] === 'track' && i === 3 && next.length === 4) {
      for (const old of path.slice(4, 6)) {
        const col = columnsOf(next, res, saved).cols.at(-1)
        if (col.last || !col.rows.some((r) => r.id === old)) break
        memory.current.set(pathId(next), old)
        next = [...next, old]
      }
      next = restore(next)
    }
    setPath(next)
  }
  // 헤더 메뉴·뒤로가기로 만들기 ↔ 보기가 바뀌면 선택창도 맞춘다
  useEffect(() => {
    if (path[0] && path[0] !== view) openView(view)
  }, [view]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!done && !restoring) setShut(false)
  }, [done, restoring])

  // 다 고른 뒤 아래로 스크롤하면 선택창을 접어 로드맵이 보이게 한다. 다시 펼쳐도 또 내리면 접힌다
  const unfolded = done && !shut
  useEffect(() => {
    if (!unfolded) return
    const start = performance.now()
    let top = window.scrollY
    const onScroll = () => {
      // 펼쳐지는 동안 브라우저가 스크롤 위치를 맞추는 것은 사용자의 스크롤로 보지 않는다
      if (performance.now() - start < FOLD_MS || window.scrollY < top) top = window.scrollY
      else if (window.scrollY > top + 8) setShut(true)
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [unfolded])

  const labelLine = labels.join('\n')
  const seen = road?.status === 'ready'
  useEffect(() => {
    labelsRef.current = labelLine.split('\n')
    const at = path[0] ?? view
    saveView(at, { path: path.length ? path : [at], labels: labelsRef.current, seen })
  }, [path, labelLine, seen]) // eslint-disable-line react-hooks/exhaustive-deps

  // 만들기에서 직업과 트랙 조합이 모두 정해지면 자동으로 저장한다
  const toSave = path[0] === 'make' ? selection : null
  const saveId = toSave && `${toSave.by}:${toSave.jobId}:${toSave.set}`
  useEffect(() => {
    if (!toSave) return
    try {
      setMade(saveRoadmap(studentId, toSave))
      setSaveFailed(false)
    } catch (e) {
      console.info('[저장] 로드맵을 저장하지 못함:', e.message)
      setMade((list) => putFirst(list, toSave))
      setSaveFailed(!studentId) // 로그인했으면 서버에 기록되므로 보기에는 나온다
    }
  }, [saveId, studentId]) // eslint-disable-line react-hooks/exhaustive-deps

  // 로그인했으면 서버가 로드맵을 줄 때 이 학생의 기록으로 남기고 hash를 함께 준다
  const hash = (studentId && road?.status === 'ready' && road.data.road.roadmap_hash) || null
  const openedKey = hash && itemKey(selection)
  useEffect(() => {
    if (openedKey) setOpened((old) => new Set(old).add(openedKey))
  }, [openedKey])
  const myCourses = useMyCourses(hash)

  // 로그인한 학생의 수강 기록. null이면 받는 중
  const [records, setRecords] = useState(studentId ? null : NO_RECORDS)
  const [recordsFailed, setRecordsFailed] = useState(false)
  useEffect(() => {
    if (!studentId) return
    let alive = true
    getStudentCourses(studentId)
      .then((r) => alive && setRecords(toRecords(r)))
      .catch((e) => {
        console.info('[api] 수강 과목을 불러오지 못함:', e.message)
        if (!alive) return
        setRecords(NO_RECORDS)
        setRecordsFailed(true)
      })
    return () => {
      alive = false
    }
  }, [studentId])

  const notices = [
    saveFailed && '로드맵을 저장하지 못했어요. 보기에는 나오지 않을 수 있어요.',
    studentId && road?.status === 'ready' && !hash && '로드맵을 내 기록에 남기지 못했어요. 보기에는 나오지 않을 수 있어요.',
    recordsFailed && '이수 과목을 불러오지 못해 추천 과목만 보여 드려요.',
    myCourses?.status === 'failed' && '고른 과목을 불러오지 못해 추천 과목을 모두 보여 드려요.',
    myCourses?.saveFailed && '고른 과목을 저장하지 못해 되돌렸어요. 다시 눌러 주세요.',
  ].filter(Boolean)

  // 로드맵을 만드는 동안에는 선택창을 접어 그림이 화면 가운데에 보이게 한다. 저장된 로드맵은 바로 오므로 접지 않는다
  const failed = road?.status === 'failed'
  const ready = road?.status === 'ready' && !!records
  const waiting = done && !failed && !ready
  useEffect(() => {
    if (!waiting || restoring) return
    const timer = setTimeout(() => setShut(true), WAIT_MS)
    return () => clearTimeout(timer)
  }, [waiting, restoring, roadName])

  // 접힌 선택창에 보여 줄 취득학점·비교과 점수와 PDF 저장
  const extra = extraName ? res[extraName] : null
  const plan = ready ? toCoursePlan(road.data, selection.tracks, records) : null
  const credits = plan && !recordsFailed ? creditsOf(records, plan.flatMap((s) => s.courses), myCourses?.codes) : null
  const points = studentId ? (extra?.status === 'ready' ? pointsOf(extra.data) : null) : undefined
  const [pdf, setPdf] = useState(null) // null | 'saving' | 'failed'
  const savePdf = async () => {
    setPdf('saving')
    try {
      await saveCareerPdf({ siteName: SITE.name, title: SITE.career, caption: SITE.caption, name: user?.name, job: selection.job, tracks: selection.tracks, semesters: plan, current, codes: myCourses?.codes, credits, points, extra })
      setPdf(null)
    } catch (e) {
      console.info('[PDF] 저장하지 못함:', e.message)
      setPdf('failed')
    }
  }
  const settled = extra?.status === 'ready' || extra?.status === 'failed' // 비교과까지 받은 뒤에 저장할 수 있다
  const progress = ready && (
    <>
      <ProgressSummary credits={credits} points={points} />
      <PdfButton state={pdf} disabled={!settled || pdf === 'saving'} onClick={savePdf} />
    </>
  )

  return (
    <main className="career">
      <div className="cp-dock">
        <CareerPicker cols={cols} res={res} path={path} labels={labels} done={done} shut={folded} progress={progress} onPick={pick} onFold={() => setShut(!shut)} onRetry={(name) => load(name).catch(() => {})} onMake={() => pick(0, 'make')} />
      </div>
      {!done ? (
        <p className="career-hint" role="status">
          <span key={pathId(path)}>{hintOf(cols.at(-1), path)}</span>
        </p>
      ) : failed ? (
        <div className="career-wait" role="alert">
          <p>{road.error.status === ANALYSIS_FAILED ? '이 직업을 분석하지 못했어요.' : '로드맵을 불러오지 못했어요. 서버가 켜져 있는지 확인해 주세요.'}</p>
          <button type="button" onClick={() => load(roadName).catch(() => {})}>
            다시 시도하기
          </button>
        </div>
      ) : ready ? (
        <>
          {notices.length > 0 && (
            <p className="career-notice" role="alert">
              {notices.join(' ')}
            </p>
          )}
          <CourseRoadmap key={roadName} data={road.data} tracks={selection.tracks} records={records} current={current} picked={myCourses}>
            <TakenPrograms state={res[extraName]} current={current} guest={!studentId} onRetry={() => load(extraName).catch(() => {})} />
          </CourseRoadmap>
          <ProgramPicks key={`pick-${extraName}`} state={res[extraName]} onRetry={() => load(extraName).catch(() => {})} />
        </>
      ) : (
        <div className="career-wait late">
          <Loading text="로드맵 생성 중..." scene="roadmap" />
        </div>
      )}
    </main>
  )
}

// 접힌 선택창은 어디를 눌러도 펼쳐지므로, 버튼을 누른 것은 선택창으로 넘기지 않는다
function PdfButton({ state, disabled, onClick }) {
  return (
    <span className="cp-pdf" onClick={(e) => e.stopPropagation()}>
      <button type="button" disabled={disabled} onClick={onClick} title={state === 'failed' ? 'PDF를 만들지 못했어요' : undefined}>
        <svg viewBox="0 0 12 14" aria-hidden="true">
          <path d="M6 1v8M2.7 5.7L6 9l3.3-3.3M1 13h10" />
        </svg>
        {state === 'saving' ? '저장 중…' : state === 'failed' ? '다시 저장하기' : 'PDF로 저장'}
      </button>
    </span>
  )
}

// 아직 다 고르지 않았을 때의 안내. 고를 단의 이름을 강조한다
function hintOf(col, path) {
  if (!path.length) return <><b>만들기</b> 또는 <b>보기</b>를 선택해 주세요</>
  if (col.canMake && !col.rows.length) return '로드맵을 만들면 여기에서 다시 볼 수 있어요'
  return <><b>{col.head}</b>{josa(col.head)} {col.last ? '선택하면 로드맵이 나와요' : '선택해 주세요'}</>
}
function josa(head) {
  const word = head.replace(/ \(.*\)$/, '') // '학부 (1트랙)'은 '학부'에 맞춘다
  return (word.charCodeAt(word.length - 1) - 0xac00) % 28 ? '을' : '를'
}
