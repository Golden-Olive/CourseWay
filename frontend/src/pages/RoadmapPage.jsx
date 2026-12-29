import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { ANALYSIS_FAILED, getJobSets, getRoadmap, toCatalog, toNcs, toUnits, getFields, toFields, findJobIn, getStudentCourses, toRecords } from '../features/roadmap/api.js'
import { loadPlan, savePlan } from '../features/roadmap/planStore.js'
import { navView, onNav, pushNav, replaceNav } from '../app/navHistory.js'
import RoadBar from '../features/roadmap/components/RoadBar.jsx'
import SemesterDetail from '../features/roadmap/components/SemesterDetail.jsx'
import SavePdfButton from '../features/roadmap/components/SavePdfButton.jsx'
import ChangeSidebar from '../features/roadmap/components/ChangeSidebar.jsx'
import Loading from '../features/roadmap/components/start/Loading.jsx'
import { byName } from '../shared/sort.js'
import ExtracurricularSection from '../features/roadmap/extracurricular/ExtracurricularSection.jsx'
import { getExtracurricular, toExtracurricular } from '../features/roadmap/extracurricular/extracurricularApi.js'
import usePageScroll from '../features/roadmap/extracurricular/usePageScroll.js'
import { saveExtracurricularPdf } from '../features/roadmap/extracurricular/exportExtracurricular.js'
import { PROGRAM_TYPES } from '../features/roadmap/extracurricular/programTypes.js'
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
// 시작 모달에서 고른 직업·트랙 세트를 저장된 계획에 반영한다. 로드맵 과목은 (직업, 세트)마다 다르므로 바뀌면 다시 전체 선택부터.
// set이 없으면(검색에서 직업만 골라 옴) 같은 직업을 보던 계획은 그대로 두고(via만 갱신), 다른 직업이면 1위 세트로 새로 시작한다
const withPicked = (plan, { jobId, set, via }) =>
  jobId === plan.jobId && (set == null || set === plan.set)
    ? { ...plan, via }
    : { ...plan, jobId, set, via, selected: [], custom: false }

// 상상로드를 받는 동안·받지 못했을 때의 안내 문구
const NOTICE = {
  analyzing: '이 직업을 분석하고 있어요. 끝나면 자동으로 채워져요.',
  making: '로드맵을 만들고 있어요. 처음 여는 조합은 수십 초 걸릴 수 있어요.',
  analysisFailed: '이 직업을 분석하지 못했어요. 새로 고치면 다시 시도해요.',
  noTracks: '이 직업에 맞는 트랙을 찾지 못해 로드맵을 만들 수 없어요.',
  loadFailed: '로드맵을 불러오지 못했어요. 서버가 켜져 있는지 확인한 뒤 새로 고쳐 주세요.',
}
const WAITING = new Set(['analyzing', 'making'])

// 같은 과목인지 비교하는 이름: 빈칸과 끝의 '및 실습'·'실습'을 빼고, 한 단계만 들으면 되는 영어커뮤니케이션은 단계(Ⅰ~Ⅳ)도 뺀다 (백엔드 same_course_key와 같은 규칙)
const courseKey = (name) => {
  const key = name.replace(/\s+/g, '').toLowerCase().replace(/(.)(및실습|실습)$/, '$1')
  return key.startsWith('영어커뮤니케이션') ? key.replace(/[ⅰⅱⅲⅳ]+$/, '') : key
}

//   starting: 이 화면 위에 시작 모달이 떠 있는가, onNeedStart: 보여 줄 직업이 없어 시작 모달을 띄워야 할 때 부른다
export default function RoadmapPage({ user, picked, starting = false, onNeedStart }) {
  // user가 없으면 로그인 없이 쓰는 모드: 1-1부터 4-2까지 모두 고를 수 있고, 저장하지 않고 이미지로만 내보낸다
  const guest = !user
  const [plan, setPlan] = useState(() => {
    const base = guest ? { jobId: null, selected: [] } : loadPlan(user.studentId)
    return picked ? withPicked(base, picked) : base
  })
  useEffect(() => {
    if (picked && !guest) savePlan(user.studentId, plan)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const [saved, setSaved] = useState(false)
  const [legendOpen, setLegendOpen] = useState(true) // 오른쪽 '이수구분 보는 법' 펼침 여부
  const [focusKind, setFocusKind] = useState(null) // 범례에서 고른 구분 키. 그 과목들을 강조한다
  const [focusUnit, setFocusUnit] = useState(null) // 직무역량 목록에서 고른 역량 이름. 그 역량을 채우는 과목들을 강조한다
  // 학기 상세: detail은 펼친 학기 번호(없으면 null), closing은 접히는 중
  const [detail, setDetail] = useState(() => navView().detail ?? null) // 뒤로·앞으로 온 경우 그 학기를 다시 펼친다
  const [closing, setClosing] = useState(false)
  const [bugiWalking, setBugiWalking] = useState(false)
  const [hoverUnits, setHoverUnits] = useState(null) // 학기 상세 카드에 올린 과목이 채우는 역량 이름들
  const [api, setApi] = useState(null) // 서버 응답 { road: 세트 로드맵, jobSets: 직업의 직무와 세트 목록 }. 없으면 과목을 비워 둔다
  const [notice, setNotice] = useState(null) // 로드맵 자리의 안내(NOTICE의 키). 없으면 null
  const semRefs = useRef([])
  const leftRef = useRef(null) // 왼쪽 영역(학기 카드 + 나의 비교과). 이 안에서 스크롤한다
  const [extra, setExtra] = useState(null) // 비교과 { total, goal, abilities }
  const [extraStatus, setExtraStatus] = useState('loading') // 'loading' | 'failed' | 'ready'
  const [flashId, setFlashId] = useState(null) // 사이드바에서 고른 능력 칸을 잠깐 강조
  const [view, setView] = useState('sem') // 왼쪽에서 지금 보이는 영역: 'sem'(학기별 로드맵) | 'ec'(나의 비교과). 사이드바가 이에 맞춰 바뀐다
  const [focusType, setFocusType] = useState(null) // 범례에서 고른 비교과 유형. 그 유형의 프로그램만 또렷하게
  const [changing, setChanging] = useState(false) // 왼쪽 '로드맵 변경' 사이드바가 열려 있는가
  const [rebuilding, setRebuilding] = useState(false) // 사이드바로 바꿔서 로드맵을 다시 만드는 중인가
  // 학기 상세를 손으로 닫을 때는 기록 칸을 고쳐 써, 뒤로가기 한 번이면 이전 화면으로 가게 한다
  const startClose = (fromNav = false) => {
    if (!fromNav) replaceNav({ detail: null })
    setClosing(true)
  }
  const pickDetail = (s) => {
    replaceNav({ detail: s }) // 상세 안에서 학기를 바꾸는 건 기록을 새로 쌓지 않는다
    setDetail(s)
  }
  const openDetail = (s) => {
    pushNav({ detail: s })
    leftRef.current?.scrollTo({ top: 0 })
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
  const [completedRes, setCompletedRes] = useState({ list: [], inProgress: [], failed: false })
  useEffect(() => {
    if (guest) return
    let alive = true
    getStudentCourses(user.studentId)
      .then((res) => {
        if (!alive) return
        const records = toRecords(res)
        setCompletedRes({ list: records.filter((c) => !c.inProgress), inProgress: records.filter((c) => c.inProgress), failed: false })
      })
      .catch((e) => {
        console.info('[api] 수강 과목을 불러오지 못함:', e.message)
        if (alive) setCompletedRes({ list: [], inProgress: [], failed: true })
      })
    return () => {
      alive = false
    }
  }, [guest, user?.studentId])

  const found = plan.jobId ? findJobIn(fields?.list, plan.jobId) : null
  const job = found?.job ?? null
  const field = found?.field ?? null
  // 고른 직업이 없거나 저장된 직업이 목록에 없으면 시작 모달에서 다시 고르게 한다
  const needStart = !plan.jobId || (!!fields && !fields.failed && !found)
  useEffect(() => {
    if (needStart && !starting) onNeedStart()
  }, [needStart, starting]) // eslint-disable-line react-hooks/exhaustive-deps

  // 직업이 정해지면 비교과(나의 비교과 영역·사이드바)를 받아 온다 (GET /api/extracurricular, 로그인했으면 토큰으로 이수 내역까지)
  useEffect(() => {
    if (!job) return
    let alive = true
    setExtra(null)
    setExtraStatus('loading')
    getExtracurricular(job, guest ? null : user.studentId, field?.art)
      .then((res) => {
        if (!alive) return
        setExtra(toExtracurricular(res))
        setExtraStatus('ready')
      })
      .catch((e) => {
        console.info('[api] 비교과를 불러오지 못함:', e.message)
        if (alive) setExtraStatus('failed')
      })
    return () => {
      alive = false
    }
  }, [job?.id, guest, user?.studentId]) // eslint-disable-line react-hooks/exhaustive-deps
  const extraAbilities = extra?.abilities ?? []
  const flashTimer = useRef(null)
  const goAbility = (id) => {
    const left = leftRef.current
    const sec = left?.querySelector('.ec')
    if (!sec) return
    left.scrollTo({ top: sec.offsetTop, behavior: 'smooth' })
    setFocusType(null) // 유형 범례 강조는 풀고, 머리글만 강조한다
    setFlashId(id)
    clearTimeout(flashTimer.current)
    flashTimer.current = setTimeout(() => setFlashId(null), 1400)
  }
  const goTop = () => leftRef.current?.scrollTo({ top: 0, behavior: 'smooth' })
  const goDown = () => {
    const left = leftRef.current
    const sec = left?.querySelector('.ec')
    if (sec) left.scrollTo({ top: sec.offsetTop, behavior: 'smooth' })
  }
  useEffect(() => {
    const el = leftRef.current
    if (!el) return
    // 비교과 영역이 화면의 절반 이상 올라오면 'ec'
    const check = () => {
      const ec = el.querySelector('.ec')
      setView(ec && el.scrollTop > ec.offsetTop / 2 ? 'ec' : 'sem')
    }
    check()
    el.addEventListener('scroll', check, { passive: true })
    return () => el.removeEventListener('scroll', check)
  }, [job?.id, detail])
  const onEc = view === 'ec' && detail === null
  usePageScroll(leftRef, !!job && detail === null && !starting && !changing) // 휠·방향키로 한 화면씩
  useEffect(() => setFocusType(null), [job?.id])
  // 브라우저 뒤로·앞으로: 기록에 적힌 학기 상세로 맞춘다
  useEffect(
    () =>
      onNav((view) => {
        const next = view.detail ?? null
        if (next === detail) return
        if (next === null) setClosing(true) // 접히는 애니메이션이 끝나면 onClosed가 detail을 비운다
        else {
          setClosing(false)
          setDetail(next)
        }
      }),
    [detail],
  )

  // 다 만들었거나 실패하면 '다시 만드는 중' 화면을 걷는다
  useEffect(() => {
    if (api || (notice && !WAITING.has(notice))) setRebuilding(false)
  }, [api, notice])
  useEffect(() => {
    if (!focusType) return
    const onKey = (e) => e.key === 'Escape' && setFocusType(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [focusType])

  // 직업이 정해지면 서버(비로그인 GET /roadmap?job=직업이름, 로그인 POST /roadmap {studentId, job})에서 학기별 과목을 받아 온다.
  // 아직 분석하지 않은 직업이면 서버가 202를 주고 분석을 시작하므로, 끝날 때까지 상태를 3초마다 확인한다(최대 5분).
  // 서버가 꺼져 있으면 과목을 비워 두고 안내 문구를 띄운다.

  useEffect(() => {
    if (!job) return
    if (picked?.data && plan.jobId === picked.jobId && plan.set === picked.set) {
      setNotice(null)
      return setApi(picked.data)
    }
    let alive = true
    let slow
    const isAlive = () => alive
    setApi(null)
    setNotice(null)
    const load = async () => {
      const jobSets = await getJobSets(job.name, { onAnalyzing: () => setNotice('analyzing'), isAlive })
      if (!alive) return
      const set = plan.set ?? jobSets.sets[0]?.set
      if (!set) return setNotice('noTracks')
      // 저장된 로드맵은 바로 오므로 1초 넘게 걸릴 때만 만드는 중이라고 알린다
      slow = setTimeout(() => setNotice('making'), 1000)
      const road = await getRoadmap(job.name, set)
      if (!alive) return
      setNotice(null)
      setApi({ road, jobSets })
    }
    load()
      .catch((e) => {
        console.info('[api] 로드맵을 불러오지 못함:', e.message)
        if (alive) setNotice(e.status === ANALYSIS_FAILED ? 'analysisFailed' : 'loadFailed')
      })
      .finally(() => clearTimeout(slow))
    return () => {
      alive = false
      clearTimeout(slow)
    }
  }, [job?.id, job?.name, plan.set])
  const baseCatalog = useMemo(() => (api ? toCatalog(api.road, api.jobSets) : EMPTY_CATALOG), [api])
  const courseByName = useMemo(() => new Map(baseCatalog.flat().map((c) => [c.name, c])), [baseCatalog])
  const unitsByCode = useMemo(() => (api ? toUnits(api.jobSets) : new Map()), [api])
  const tracks = api ? api.road.tracks.map((t) => t.name) : [] // 고른 세트의 트랙 (앞이 1트랙)
  const ncs = api ? toNcs(api.jobSets) : null

  // 현재 학기 번호(0~7, 4학년 2학기까지 모두 이수했으면 8). 이보다 앞선 학기는 이미 들은 학기라 바꿀 수 없다.
  const current = guest ? -1 : user.finishedAll ? 8 : ((user.grade ?? 1) - 1) * 2 + ((user.semester ?? 1) - 1)
  const completed = guest ? [] : completedRes.list
  // 남은 학기의 과목: 이미 들었거나 듣고 있는 과목은 빼고, 지금 수강 중인 학기는 수강 중인 과목을 그대로 보여 준다
  const catalog = useMemo(() => {
    const { list, inProgress } = completedRes
    if (guest || !api) return baseCatalog
    const codes = new Set([...list, ...inProgress].map((c) => c.code))
    const keys = new Set([...list, ...inProgress].map((c) => courseKey(c.name)))
    return baseCatalog.map((courses, s) => {
      const now = inProgress.filter((c) => c.semester === LABELS[s])
      if (now.length)
        return now.map((c) => courseByName.get(c.name) ?? { code: c.code, name: c.name, credits: c.credits, kinds: kindsFromCategory(c.category), description: c.description ?? '', units: unitsByCode.get(c.code) ?? [] })
      return courses.filter((c) => !codes.has(c.code) && !keys.has(courseKey(c.name)))
    })
  }, [baseCatalog, completedRes, guest]) // eslint-disable-line react-hooks/exhaustive-deps
  const creditsByName = new Map(catalog.flat().map((c) => [c.name, c.credits]))
  // 남은(고를 수 있는) 모든 학기의 과목. 사용자가 직접 고르기 전(plan.custom이 아니면)에는 전부 선택된 상태로 본다.
  const pickable = catalog.slice(Math.max(current, 0)).flat().map((c) => c.name)
  const selected = new Set(plan.custom ? plan.selected : pickable)

  function update(next) {
    setPlan(next)
    if (!guest) {
      savePlan(user.studentId, next)
      setSaved(true)
    }
  }
  const toggle = (name) =>
    update({ ...plan, custom: true, selected: selected.has(name) ? [...selected].filter((n) => n !== name) : [...selected, name] })

  // 남은 모든 학기의 과목을 한 번에 선택/해제
  const allOn = pickable.length > 0 && pickable.every((n) => selected.has(n))
  const toggleAll = () =>
    update({ ...plan, custom: true, selected: allOn ? [...selected].filter((n) => !pickable.includes(n)) : [...new Set([...selected, ...pickable])] })

  const kindRank = (c) => Math.min(9, ...kindsOf(c).map((k) => KIND_RANK[k.type] ?? 9))
  const byKind = (a, b) => kindRank(a) - kindRank(b) || byName(a, b)
  // 이미 들은 학기: 수강 기록(서버). 이수구분은 이 직업 로드맵에 있는 과목이면 서버 값, 없으면 수강 기록의 구분을 쓴다.
  // 남은 학기: 로드맵 과목
  const rowsOf = (s) =>
    (s < current
      ? completed.filter((c) => c.semester === LABELS[s]).map((c) => {
          const road = courseByName.get(c.name)
          return { name: c.name, credits: c.credits, kinds: road?.kinds.length ? road.kinds : kindsFromCategory(c.category), description: road?.description || c.description || '', units: unitsByCode.get(c.code) ?? [] }
        })
      : catalog[s]
    ).slice().sort(byKind)
  const semCredits = (s) =>
    s < current ? rowsOf(s).reduce((a, c) => a + (c.credits ?? 0), 0) : rowsOf(s).filter((c) => selected.has(c.name)).reduce((a, c) => a + (c.credits ?? 0), 0)

  const totalCredits = completed.reduce((a, c) => a + c.credits, 0) + [...selected].reduce((a, n) => a + (creditsByName.get(n) ?? 0), 0)
  const ncsGot = ncs?.reduce((a, u) => a + u.got, 0) ?? 0
  const ncsNeed = ncs?.reduce((a, u) => a + u.need, 0) ?? 0
  // 역량 이름 → 그 역량을 채우는 과목 이름들(화면의 8개 학기 카드에 있는 과목만)
  const unitCourses = new Map()
  LABELS.forEach((_, s) =>
    rowsOf(s).forEach((c) => {
      for (const name of c.units) {
        if (!unitCourses.has(name)) unitCourses.set(name, new Set())
        unitCourses.get(name).add(c.name)
      }
    }),
  )
  const focusSet = focusUnit ? unitCourses.get(focusUnit) ?? new Set() : null

  // 내가 이미 가진 트랙(2학년 이상). 직업의 추천 트랙과 겹치면 "내 트랙"으로 표시한다.
  const myTracks = [user?.tracks?.first, user?.tracks?.second].filter(Boolean).map((t) => t.replace(/트랙$/, ''))
  // 트랙 없이 학과에 소속된 학생(department가 '…학과/학부')은 '내 학과'로 보여 준다
  const myDept = /(학과|학부)$/.test(user?.department ?? '') ? user.department : null
  const myLabel = !myTracks.length && myDept ? '내 학과' : '내 트랙'
  const myLine = guest ? null : myTracks.length ? myTracks.join(', ') : myDept ?? '아직 없어요' // 비로그인이면 줄을 보여 주지 않는다(PDF도 같음)

  function saveImage() {
    saveRoadmapPdf({
      siteName: SITE.name,
      title: guest ? '나의 상상로드' : `${user.name} 님의 상상로드`,
      jobName: job.name,
      field,
      tracks,
      myLabel,
      myLine,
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

  function saveExtracurricular() {
    saveExtracurricularPdf({
      siteName: SITE.name,
      title: guest ? '나의 비교과' : `${user.name} 님의 비교과`,
      jobName: job.name,
      field,
      abilities: extraAbilities,
      record: guest ? null : { total: extra.total, goal: extra.goal || 800, doneCount: extra.doneCount, donePrograms: extra.donePrograms },
    })
  }

  const shownCredits = useCountUp(totalCredits)

  return (
    <main className={`roadmap${job ? ' titled' : ''}`}>
      {!job && (
      <div className="rm-title">
        <h1>나의 상상로드</h1>
        {plan.jobId && fields?.failed && <p className="rm-status failed" role="status">직업 목록을 불러오지 못했어요.</p>}
      </div>
      )}

      {job && (
        <div className="rm-body" key={'b-' + job.id}>
          <div ref={leftRef} className={`rm-left${detail !== null && !closing ? ' open' : ''}${detail === null ? ' ec-scroll' : ''}`} style={{ '--field': found.field.color, '--field-ink': found.field.ink }}>
          <div className="rm-sempage">
          <div className="rm-hellorow">
            <h2 className="rm-hello" key={'h-' + job.id}>{guest ? '나의' : `${user.name} 님의`} 상상로드</h2>
            {detail === null && <SavePdfButton onClick={saveImage} />}
            {completedRes.failed && detail === null && (
              <p className="rm-status failed" role="status">
                수강 기록을 불러오지 못했어요.
              </p>
            )}
            {notice && detail === null && (
              <p className={`rm-status${WAITING.has(notice) ? '' : ' failed'}`} role="status">
                {NOTICE[notice]}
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
              <button type="button" className={`hd-btn sel-all${allOn ? ' on' : ''}`} role="checkbox" aria-checked={allOn} onClick={toggleAll}>
                <i className="ck" aria-hidden="true">
                  <svg viewBox="0 0 12 12">
                    <path d="M3 6.3l2.1 2.1L9.1 4.1" />
                  </svg>
                </i>
                <span>과목 전체 선택</span>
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
                            <i className="ck" aria-hidden="true">
                              <svg viewBox="0 0 12 12">
                                <path d="M3 6.3l2.1 2.1L9.1 4.1" />
                              </svg>
                            </i>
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
              closing={closing}
              bugiWalking={bugiWalking}
              getOrigin={(i) => semRefs.current[i]?.getBoundingClientRect()}
              onHoverUnits={setHoverUnits}
              getNameRect={(i, j) => semRefs.current[i]?.querySelectorAll('li')[j]?.querySelector('.cn')?.getBoundingClientRect()}
              onPick={pickDetail}
              onToggle={toggle}
              onBack={startClose}
              onClosed={() => {
                setDetail(null)
                setClosing(false)
              }}
            />
          )}
          </div>
          {detail === null && (
            <button type="button" className="ec-down" onClick={goDown}>
              ↓ 나의 비교과
            </button>
          )}
          </div>
          {detail === null && <ExtracurricularSection abilities={extraAbilities} status={extraStatus} flashId={flashId} focusType={focusType} onToTop={goTop} onSavePdf={saveExtracurricular} />}
          </div>

          <aside className="panel" style={{ '--field': found.field.color, '--field-ink': found.field.ink }}>
            <section className="job-sec">
              <div className="job-head">
                <h3>선택한 직업</h3>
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
                <p className="muted">{notice === 'noTracks' ? '이 직업에 맞는 트랙을 찾지 못했어요' : '준비 중'}</p>
              )}
              {myLine && <p className="my-tracks"><em>{myLabel}</em>{myLine}</p>}
            </section>
            <section className="credit-sec">
              <div className="credit-pair">
                <div>
                  <h3>취득예정학점</h3>
                  <p className="big">
                    {shownCredits}
                    <span> / {GRADUATION}</span>
                  </p>
                  <p className="sub">
                    이수 <b>{completed.reduce((a, c) => a + c.credits, 0)}학점</b>
                  </p>
                </div>
                <div>
                  <h3>취득 비교과 점수</h3>
                  <p className="big">
                    {extra?.total ?? 0}
                    <span> / {extra?.goal || 800}</span>
                  </p>
                  <p className="sub">
                    이수 <b>{extra?.doneCount ?? 0}개</b> 프로그램
                  </p>
                </div>
              </div>
            </section>
            <section className="unit-sec swap-sec">
              <div className={`swap-view${onEc ? ' off' : ''}`} aria-hidden={onEc}>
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
              </div>
              <div className={`swap-view${onEc ? '' : ' off'}`} aria-hidden={!onEc}>
                <div className="unit-head">
                  <h3>직업공통능력 · 비교과</h3>
                  <small>채울 수 있는 프로그램</small>
                </div>
                {extraAbilities.length ? (
                  <ul className="ec-units">
                    {extraAbilities.map((a) => (
                      <li key={a.id}>
                        <button type="button" disabled={!onEc} title={`${a.name} 비교과 보기`} onClick={() => goAbility(a.id)}>
                          <span className="un">{a.name}</span>
                          <span className="cnt">
                            {a.programs.length}
                            <small>개</small>
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">{extraStatus === 'loading' ? '불러오는 중' : extraStatus === 'failed' ? '비교과를 불러오지 못했어요' : '이 직업과 연결된 능력이 아직 없어요'}</p>
                )}
              </div>
            </section>
            <section className={`legend swap-sec${legendOpen ? ' open' : ''}`}>
              <div className={`swap-view${onEc ? ' off' : ''}`} aria-hidden={onEc}>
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
              </div>
              <div className={`swap-view ec-legend${onEc ? '' : ' off'}`} aria-hidden={!onEc}>
                <button type="button" className="legend-toggle" aria-expanded={legendOpen} onClick={() => setLegendOpen((v) => !v)}>
                  <h3>비교과 유형 보는 법</h3>
                  <svg viewBox="0 0 12 8" aria-hidden="true"><path d="M1.5 1.5 6 6l4.5-4.5" /></svg>
                </button>
                {legendOpen && (
                  <dl>
                    {PROGRAM_TYPES.map((t) => (
                      <Fragment key={t.key}>
                        <dt>
                          <button
                            type="button"
                            className={`ec-type ${t.key}${focusType === t.type ? ' sel' : ''}`}
                            aria-pressed={focusType === t.type}
                            title={`${t.type} 프로그램만 강조`}
                            disabled={!onEc}
                            onClick={() => setFocusType((v) => (v === t.type ? null : t.type))}
                          >
                            {t.tag}
                          </button>
                        </dt>
                        <dd>{t.type}</dd>
                      </Fragment>
                    ))}
                  </dl>
                )}
              </div>
            </section>
          </aside>
        </div>
      )}

      {!job && <div className="rm-empty" />}
      {rebuilding && (
        <div className="cs-wait">
          <Loading scene="change" text="로드맵을 다시 만드는 중..." note="기다리게 해서 미안해요. 조금만 기다려 주세요" />
        </div>
      )}
      {job && (
        <ChangeSidebar
          open={changing}
          onToggle={setChanging}
          kind={plan.via === 'track' ? 'jobs' : 'tracks'}
          jobId={plan.jobId}
          jobName={job.name}
          set={api?.road?.set ?? plan.set ?? null}
          setName={tracks.join(' · ')}
          sets={api?.jobSets?.sets ?? null}
          onApply={(next) => {
            setRebuilding(true)
            update({ ...plan, ...next, selected: [], custom: false })
            setChanging(false)
          }}
          onRestart={() => {
            setChanging(false)
            onNeedStart()
          }}
        />
      )}
      <RoadBar key={'r-' + (job?.id ?? 'none')} labels={LABELS} current={current} focus={detail !== null && !closing ? detail : null} onWalk={setBugiWalking} goal={job ? job.name : '목표 직업'} />
    </main>
  )
}
