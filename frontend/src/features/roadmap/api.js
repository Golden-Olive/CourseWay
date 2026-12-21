// 상상로드 화면 데이터 요청과 응답 변환.
// 서버 응답 형식은 backend/app/server/api/routers/roadmap.py, schemas/roadmap.py 참고.
import { apiGet, apiPost } from '../../shared/api/client.js'
import { FIELD_STYLES } from './fieldStyles.js'

// ----------------------------------------------------------------------
// 전체 학기 로드맵 (백엔드 app/server/api/routers/roadmap.py, schemas/roadmap.py)
//   비로그인  GET  /roadmap?job=직업이름                       → 전 학기 DB 기본 로드맵
//   로그인    POST /roadmap 본문 { studentId, job }            → 들은 학기는 학생 과목 그대로(taken: true), 뒤 학기는 DB 로드맵
//   (docs/CourseWay API 명세서.md. 학번이 주소에 드러나지 않도록 로그인은 POST)
//   - 200: { job, semesters: [{ semester:'2-1', credits, courses:[{ id, name, credit, required, relevance }] }],
//            ncs_coverage: { covered, total, duties:[이름], missing:[이름] } }
//   - 202: 아직 분석하지 않은 직업 → 서버가 뒤에서 분석 시작. { job, status, detail }
//   GET /roadmap/status?job=직업이름 → { job, status: ready|processing|failed|not_started, detail }
// ----------------------------------------------------------------------
export const getRoadmap = (job, studentId) =>
  studentId ? apiPost('/api/roadmap', { studentId, job }) : apiGet('/api/roadmap', { job })
export const getRoadmapStatus = (job) => apiGet('/api/roadmap/status', { job })
// 학기 하나 + 과목별 관련 직무 (지금 화면에서는 쓰지 않음)
export const getSemester = (job, semester) => apiGet('/api/roadmap/semester', { job, semester })

// ----------------------------------------------------------------------
// 학생 수강 과목 (백엔드 app/server/api/routers/students.py)
//   POST /students/courses  본문 { studentId } (학번이 주소에 드러나지 않도록 POST)
//   - 200: { studentId, name, semesters: [{ semester:'1-1', courses:[{ code, name, credits, category, inProgress }] }] }
//   - 404: 없는 학번
// ----------------------------------------------------------------------
export const getStudentCourses = (studentId) => apiPost('/api/students/courses', { studentId })

// 응답 → 이수한 과목 목록 [{ semester:'1-1', code, name, credits, category }]. 수강 중인 과목은 뺀다.
export const toCompleted = (res) =>
  res.semesters.flatMap((s) =>
    s.courses.filter((c) => !c.inProgress).map((c) => ({ semester: s.semester, code: c.code, name: c.name, credits: c.credits, category: c.category })),
  )

// 200 응답인지(로드맵) 202 응답인지(분석 상태) 구분
export const isBuilding = (res) => !res?.semesters && typeof res?.status === 'string'

const LABELS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2', '4-1', '4-2']

// 응답 → 화면에서 쓰는 학기별 과목 배열. 서버가 비워 둔 학기는 빈 배열.
//   credits: 서버에 학점 정보가 없으면 null
//   kinds: 이수구분 [{ track, type }] (추천 트랙 기준, backend/input/courses.json), description: 과목 설명
export const toCatalog = (res) =>
  LABELS.map((label) =>
    (res.semesters.find((s) => s.semester === label)?.courses ?? []).map((c) => ({
      name: c.name,
      credits: c.credit ?? null,
      required: c.required,
      code: c.id,
      relevance: c.relevance,
      kinds: c.kinds ?? [],
      description: c.description ?? '',
    })),
  )

// 응답 → 직업 추천 트랙 이름 (앞이 1트랙)
export const toTracks = (res) => res.tracks ?? []

// GET /roadmap/semester 응답 → { 과목 이름: [{ name: 직무, units: [NCS 능력단위], inJob: 선택한 직업의 직무인가 }] }
//   서버는 (직무, 능력단위)마다 한 줄이라 같은 직무가 여러 번 오므로 직무 이름으로 묶는다. 선택한 직업의 직무가 먼저, 그다음 기여도 순.
export const toUnits = (res) =>
  new Map(
    res.courses.map((c) => {
      const byName = new Map()
      for (const d of c.duties) {
        const u = byName.get(d.name) ?? { name: d.name, units: [], inJob: false, relevance: 0 }
        if (d.ncs_unit && !u.units.includes(d.ncs_unit)) u.units.push(d.ncs_unit)
        u.inJob = u.inJob || d.selected
        u.relevance = Math.max(u.relevance, d.relevance ?? 0)
        byName.set(d.name, u)
      }
      return [c.name, [...byName.values()].sort((a, b) => b.inJob - a.inJob || b.relevance - a.relevance)]
    }),
  )

// 응답 → 오른쪽 패널 직무역량 목록. 서버는 직업의 직무(NCS 세분류)마다 '관련 과목이 있는지'만 준다.
//   관련 과목이 있는 직무는 got 1/1, 없는 직무는 0/1 (과목 선택과 무관하게 고정)
export const toNcs = (res) => {
  const cov = res.ncs_coverage
  if (!cov?.total) return null
  return [
    ...cov.duties.map((name) => ({ name, need: 1, got: 1, courses: [] })),
    ...cov.missing.map((name) => ({ name, need: 1, got: 0, courses: [] })),
  ]
}

// ----------------------------------------------------------------------
// 직업 선택 화면: 분야 + 분야별 직업 (GET /fields, 백엔드 app/server/api/routers/fields.py)
//   응답: [{ id, slug, name, description, jobs: [{ code, name }] }]
// ----------------------------------------------------------------------
export const getFields = () => apiGet('/api/fields')

// 서버가 주지 않는 화면용 값(분야 색)은 fieldStyles.js 팔레트에서 가져온다.
//   분야 색·그림: slug(NCS 대분류 코드)로 고르고, 모르는 slug는 남은 색을 차례로 쓴다.
//   직업 아이콘·설명은 서버에 없어 기본값(💼, 빈 설명)을 쓴다. 추천 트랙·NCS는 GET /roadmap 응답을 쓴다.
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
