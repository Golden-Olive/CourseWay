// 상상로드 화면 데이터 요청과 응답 변환.
// 서버 응답 형식은 backend/app/server/api/routers/sangsang.py, schemas/sangsang.py 와 docs/CourseWay API 명세서.md 참고.
import { ApiError, apiGet, apiPost } from '../../shared/api/client.js'
import { FIELD_STYLES } from './fieldStyles.js'

// ----------------------------------------------------------------------
// 상상로드 (/sangsang)
//   set: 트랙 세트. 트랙 코드를 쉼표로 이은 값(트랙 2개 'V021,V022' 또는 학과 1개 'Y050')
//   GET /sangsang/job/sets?job=직업이름     → { job, code, duties:[{ code, name, relevance }],
//                                              sets:[{ set, rank, kind, tracks:[{ code, name }], score, reason, evidence:[...] }] }
//   GET /sangsang/job/status?job=직업이름   → { job, status: ready|processing|failed|not_started, detail }
//   GET /sangsang/tracks                    → { tracks:[{ code, name }], departments:[{ code, name }] }
//   GET /sangsang/track/jobs?set=           → { set, tracks, jobs:[{ rank, job, code, score, reason, evidence }] }
//   GET /sangsang/roadmap?job=&set=         → { job, set, tracks, total_credits, semesters:[{ semester, credits, courses:[{ code, name, credit, reason }] }] }
// ----------------------------------------------------------------------
const AI_TIMEOUT = 300_000 // 처음 고른 세트는 추천 이유를 AI로 쓴다
const START_TIMEOUT = 30_000 // 서버를 켠 뒤 첫 상상로드 요청은 서버가 그래프를 읽고 서비스를 준비하느라 오래 걸릴 수 있다
const BUILD_TIMEOUT = 300_000 // 처음 여는 (직업, 세트)는 로드맵을 만들어 저장한다(수십 초)
const POLL_MS = 3000
const POLL_MAX = 100

export const ANALYSIS_FAILED = 409 // 직업 분석 실패(서버가 로드맵 요청에 주는 상태 코드와 같은 값)
export const getTracks = () => apiGet('/api/sangsang/tracks', {}, { timeout: START_TIMEOUT })
export const getTrackJobs = (set) => apiGet('/api/sangsang/track/jobs', { set }, { timeout: AI_TIMEOUT })
export const getRoadmap = (job, set) => apiGet('/api/sangsang/roadmap', { job, set }, { timeout: BUILD_TIMEOUT })

const wait = (ms) => new Promise((r) => setTimeout(r, ms))

// 직업의 직무와 추천 트랙 세트. 아직 분석하지 않은 직업이면 서버가 202를 주고 분석을 시작하므로,
// 끝날 때까지 상태를 3초마다 확인하고(최대 5분) 다시 요청한다.
//   onAnalyzing: 분석을 기다리기 시작할 때 부른다, isAlive: 화면이 닫히면 false를 주어 확인을 멈춘다(null을 돌려준다)
export async function getJobSets(job, { onAnalyzing, isAlive }) {
  for (let n = 0; n < POLL_MAX; ) {
    const res = await apiGet('/api/sangsang/job/sets', { job }, { timeout: AI_TIMEOUT })
    if (res.sets) return res
    let { status, detail } = res
    if (isAlive()) onAnalyzing()
    while (status !== 'ready') {
      if (status === 'failed') throw new ApiError(detail, ANALYSIS_FAILED)
      if (n++ >= POLL_MAX) break
      await wait(POLL_MS)
      if (!isAlive()) return null
      // 한 번 확인에 실패해도 다음 차례에 다시 확인한다
      ;({ status, detail } = await apiGet('/api/sangsang/job/status', { job }).catch(() => ({ status: 'processing' })))
    }
  }
  throw new ApiError('직업 분석이 끝나지 않음', 0)
}

// ----------------------------------------------------------------------
// 학생 수강 과목 (백엔드 app/server/api/routers/students.py)
//   POST /students/courses  본문 { studentId } (학번이 주소에 드러나지 않도록 POST)
//   - 200: { studentId, name, semesters: [{ semester:'1-1', courses:[{ code, name, credits, category, inProgress, description }] }] }
//   - 404: 없는 학번
// ----------------------------------------------------------------------
export const getStudentCourses = (studentId) => apiPost('/api/students/courses', { studentId })

// 응답 → 수강 기록 [{ semester:'1-1', code, name, credits, category, inProgress, description }]
export const toRecords = (res) =>
  res.semesters.flatMap((s) =>
    s.courses.map((c) => ({ semester: s.semester, code: c.code, name: c.name, credits: c.credits, category: c.category, inProgress: Boolean(c.inProgress), description: c.description ?? '' })),
  )

const LABELS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2', '4-1', '4-2']
const REQUIRED = new Set(['전필', '전기', '교필'])

// 과목의 이수구분 [{ track: 0(1트랙) | 1(2트랙) | null, type }].
//   로드맵의 reason('빅데이터트랙 전필', '교양필수')이나 고른 세트의 근거(evidence)에 적힌 것만 쓴다. '선수: …', '웹 보충' 과목은 구분을 알 수 없어 빈 배열.
function kindsOf(course, tracks, evidence) {
  if (course.reason === '교양필수') return [{ track: null, type: '교필' }]
  const [, name, type] = course.reason.match(/^(.+) (전필|전기|전선)$/) ?? [null, evidence?.track, evidence?.isu_type]
  const track = tracks.findIndex((t) => t.name === name)
  return type && track >= 0 ? [{ track, type }] : []
}

// 로드맵 응답 + 직업의 세트 목록 → 화면에서 쓰는 학기별 과목 배열
//   units: 과목이 기여하는 이 직업의 직무 이름. 근거는 세트마다 그 트랙 과목만 담고 있어 모든 세트의 것을 모은다
export function toCatalog(road, jobSets) {
  const mine = new Map(jobSets.sets.find((s) => s.set === road.set)?.evidence.map((e) => [e.course_code, e]))
  const units = toUnits(jobSets)
  return LABELS.map((label) =>
    (road.semesters.find((s) => s.semester === label)?.courses ?? []).map((c) => {
      const kinds = kindsOf(c, road.tracks, mine.get(c.code))
      // description: 과목 설명(서버 input/courses.json의 강의계획서 개요). 학기 상세의 '과목 설명'에 쓴다
      return { code: c.code, name: c.name, credits: c.credit, kinds, description: c.description ?? '', required: kinds.some((k) => REQUIRED.has(k.type)), units: units.get(c.code) ?? [] }
    }),
  )
}

// 직업의 세트 목록 → Map(과목 코드 → 그 과목이 기여하는 직무 이름들)
export function toUnits(jobSets) {
  const units = new Map()
  for (const e of jobSets.sets.flatMap((s) => s.evidence)) units.set(e.course_code, [...new Set([...(units.get(e.course_code) ?? []), ...e.duties])])
  return units
}

// 직업의 직무(NCS 세분류) 목록. 관련 과목이 있는 직무는 got 1/1, 없는 직무는 0/1이고 있는 직무가 먼저 온다
export function toNcs(jobSets) {
  if (!jobSets.duties.length) return null
  const linked = new Set([...toUnits(jobSets).values()].flat())
  return jobSets.duties.map((d) => ({ name: d.name, need: 1, got: linked.has(d.name) ? 1 : 0 })).sort((a, b) => b.got - a.got)
}

// ----------------------------------------------------------------------
// 직업 선택 화면: 분야 + 분야별 직업 (GET /fields, 백엔드 app/server/api/routers/fields.py)
//   응답: [{ id, slug, name, description, jobs: [{ code, name }] }]
// ----------------------------------------------------------------------
export const getFields = () => apiGet('/api/fields')

// 서버가 주지 않는 화면용 값(분야 색)은 fieldStyles.js 팔레트에서 가져온다.
//   분야 색·그림: slug(NCS 대분류 코드)로 고르고, 모르는 slug는 남은 색을 차례로 쓴다.
//   직업 아이콘·설명은 서버에 없어 기본값(💼, 빈 설명)을 쓴다. 추천 트랙·NCS는 /sangsang 응답을 쓴다.
const SLUG_STYLE = { 20: 'dev', 19: 'elec', '08': 'design' }

export function toFields(res) {
  const styles = FIELD_STYLES
  const used = new Set()
  const pickStyle = (slug) => {
    const known = styles.find((s) => s.id === SLUG_STYLE[slug] && !used.has(s.id))
    const style = known ?? styles.find((s) => !used.has(s.id)) ?? styles[used.size % styles.length]
    used.add(style.id)
    return style
  }
  return res.map((f) => {
    const style = pickStyle(f.slug)
    return {
      ...style,
      id: `f${f.id}`,
      art: style.id, // FieldIcon 그림 이름
      name: f.name,
      desc: f.description ?? '',
      jobs: f.jobs.map((j) => ({ icon: '💼', desc: '', id: j.code, name: j.name })),
    }
  })
}

// 분야 목록에서 직업 id로 { job, field } 찾기
export function findJobIn(fields, jobId) {
  for (const field of fields ?? []) {
    const job = field.jobs.find((j) => j.id === jobId)
    if (job) return { job, field }
  }
  return null
}
