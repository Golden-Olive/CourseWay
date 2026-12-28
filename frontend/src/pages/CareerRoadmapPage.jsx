import { useEffect, useRef, useState } from 'react'
import { ANALYSIS_FAILED, getStudentCourses, toRecords } from '../features/roadmap/api.js'
import Loading from '../features/roadmap/components/start/Loading.jsx'
import CareerPicker from '../features/career/CareerPicker.jsx'
import CourseRoadmap from '../features/career/CourseRoadmap.jsx'
import { ProgramPicks, ProgramRoadmap } from '../features/career/ProgramSections.jsx'
import { columnsOf, selectionOf } from '../features/career/columns.js'
import { loadRoadmaps, loadView, saveRoadmap, saveView } from '../features/career/careerStore.js'
import useResources from '../features/career/useResources.js'

const NO_RECORDS = []
const pathId = (path) => path.join('>')

// 진로로드맵 화면 (상상로드와 별개): 위쪽 선택창에서 직업 + 트랙 조합을 고르면 아래에 교과 로드맵, 비교과 로드맵, 추천 비교과가 차례로 나온다
//   view: 'make'(만들기) | 'list'(보기). 선택창 첫 단과 헤더 메뉴가 같은 값을 쓴다. onView(view): 화면 바꾸기
export default function CareerRoadmapPage({ user, view, onView }) {
  const studentId = user?.studentId ?? null
  const current = user && !user.finishedAll ? `${user.grade ?? 1}-${user.semester ?? 1}` : null
  const { res, load } = useResources()
  const [saved, setSaved] = useState(() => loadRoadmaps(studentId))
  const [saveFailed, setSaveFailed] = useState(false)
  const [initial] = useState(() => {
    const last = loadView()
    return last?.path?.[0] === view ? last : { path: [view], labels: [], shut: false }
  })
  const [path, setPath] = useState(initial.path)
  const [shut, setShut] = useState(initial.shut)
  const labelsRef = useRef(initial.labels)
  // 앞 단계 경로 → 거기서 마지막으로 고른 값. 상위를 바꿨다가 돌아오면 아래 선택을 되살린다
  const memory = useRef(new Map(initial.path.map((id, i) => [pathId(initial.path.slice(0, i)), id])))

  const { cols, done } = columnsOf(path, res, saved)
  const labels = path.map((id, i) => cols[i]?.rows.find((r) => r.id === id)?.label ?? labelsRef.current[i] ?? '')
  const folded = shut && done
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
  const pick = (i, id) => {
    const before = path.slice(0, i)
    if (path[i] === id) {
      memory.current.delete(pathId(before)) // 고른 것을 다시 누르면 취소
      return setPath(before)
    }
    memory.current.set(pathId(before), id)
    let next = restore([...before, id])
    // 1트랙만 바꾸면 2트랙은 그대로 둔다
    if (path[1] === 'track' && i === 3 && next.length === 4 && path[4]) {
      const col = columnsOf(next, res, saved).cols.at(-1)
      if (col.head === '2트랙' && col.rows.some((r) => r.id === path[4])) {
        memory.current.set(pathId(next), path[4])
        next = restore([...next, path[4]])
      }
    }
    setPath(next)
    if (i === 0 && id !== view) onView(id)
  }
  // 헤더 메뉴·뒤로가기로 만들기 ↔ 보기가 바뀌면 선택창도 맞춘다
  useEffect(() => {
    if (path[0] && path[0] !== view) setPath(restore([view]))
  }, [view]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!done) setShut(false)
  }, [done])

  const labelLine = labels.join('\n')
  useEffect(() => {
    labelsRef.current = labelLine.split('\n')
    saveView({ path, labels: labelsRef.current, shut })
  }, [path, labelLine, shut])

  // 만들기에서 직업과 트랙 조합이 모두 정해지면 자동으로 저장한다
  const toSave = path[0] === 'make' ? selection : null
  const saveId = toSave && `${toSave.by}:${toSave.jobId}:${toSave.set}`
  useEffect(() => {
    if (!toSave) return
    try {
      setSaved(saveRoadmap(studentId, toSave))
      setSaveFailed(false)
    } catch (e) {
      console.info('[저장] 로드맵을 저장하지 못함:', e.message)
      setSaveFailed(true)
    }
  }, [saveId, studentId]) // eslint-disable-line react-hooks/exhaustive-deps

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

  return (
    <main className="career">
      <div className="cp-dock">
        <CareerPicker cols={cols} res={res} path={path} labels={labels} done={done} shut={folded} onPick={pick} onFold={() => setShut(!shut)} onRetry={(name) => load(name).catch(() => {})} onMake={() => pick(0, 'make')} />
      </div>
      {!done ? (
        <p className="career-hint">{hintOf(cols.at(-1), path)}</p>
      ) : road?.status === 'failed' ? (
        <div className="career-wait" role="alert">
          <p>{road.error.status === ANALYSIS_FAILED ? '이 직업을 분석하지 못했어요.' : '로드맵을 불러오지 못했어요. 서버가 켜져 있는지 확인해 주세요.'}</p>
          <button type="button" onClick={() => load(roadName).catch(() => {})}>
            다시 시도하기
          </button>
        </div>
      ) : road?.status === 'ready' && records ? (
        <>
          {(saveFailed || recordsFailed) && (
            <p className="career-notice" role="alert">
              {[saveFailed && '로드맵을 저장하지 못했어요. 보기에는 나오지 않을 수 있어요.', recordsFailed && '이수 과목을 불러오지 못해 추천 과목만 보여 드려요.'].filter(Boolean).join(' ')}
            </p>
          )}
          <CourseRoadmap key={roadName} data={road.data} tracks={selection.tracks} records={records} current={current} />
          <ProgramRoadmap key={`road-${extraName}`} state={res[extraName]} current={current} guest={!studentId} onRetry={() => load(extraName).catch(() => {})} />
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

// 아직 다 고르지 않았을 때의 안내
function hintOf(col, path) {
  if (!path.length) return '만들기 또는 보기를 선택해 주세요'
  if (col.canMake && !col.rows.length) return '로드맵을 만들면 여기에서 다시 볼 수 있어요'
  if (col.last) return `${col.head}${josa(col.head)} 선택하면 로드맵이 나와요`
  return `${col.head}${josa(col.head)} 선택해 주세요`
}
const josa = (word) => ((word.charCodeAt(word.length - 1) - 0xac00) % 28 ? '을' : '를')
