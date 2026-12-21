// 상상로드 화면 데이터 요청과 응답 변환.
// 서버 응답 형식은 backend/app/server/api/routers/roadmap.py, schemas/roadmap.py 참고.
import { apiGet } from '../../shared/api/client.js'

// ----------------------------------------------------------------------
// 전체 학기 로드맵 (백엔드 app/server/api/routers/roadmap.py, schemas/roadmap.py)
//   GET /roadmap?job=직업이름
//   - 200: { job, semesters: [{ semester:'2-1', credits, courses:[{ id, name, credit, required, relevance }] }],
//            ncs_coverage: { covered, total, duties:[이름], missing:[이름] } }
//   - 202: 아직 분석하지 않은 직업 → 서버가 뒤에서 분석 시작. { job, status, detail }
//   GET /roadmap/status?job=직업이름 → { job, status: ready|processing|failed|not_started, detail }
// ----------------------------------------------------------------------
export const getRoadmap = (job) => apiGet('/api/roadmap', { job })
export const getRoadmapStatus = (job) => apiGet('/api/roadmap/status', { job })
// 학기 하나 + 과목별 관련 직무 (지금 화면에서는 쓰지 않음)
export const getSemester = (job, semester) => apiGet('/api/roadmap/semester', { job, semester })

// 200 응답인지(로드맵) 202 응답인지(분석 상태) 구분
export const isBuilding = (res) => !res?.semesters && typeof res?.status === 'string'

const LABELS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2', '4-1', '4-2']

// 응답 → 화면에서 쓰는 학기별 과목 배열 (mocks/catalog.json과 같은 모양). 서버가 비워 둔 학기는 빈 배열.
//   credits: 서버에 학점 정보가 없으면 null
export const toCatalog = (res) =>
  LABELS.map((label) =>
    (res.semesters.find((s) => s.semester === label)?.courses ?? []).map((c) => ({
      name: c.name,
      credits: c.credit ?? null,
      required: c.required,
      code: c.id,
      relevance: c.relevance,
    })),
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

// 서버가 주지 않는 화면용 값(색·아이콘·추천 트랙·NCS)은 mocks/jobs.js에서 가져온다.
//   분야 색·아이콘: slug(NCS 대분류 코드)로 고르고, 모르는 slug는 남은 색을 차례로 쓴다.
//   직업: 이름이 같은 예시 직업이 있으면 그 추천 트랙·NCS·아이콘·설명을 붙인다.
const SLUG_STYLE = { 20: 'dev', 19: 'elec', '08': 'design' }
const norm = (s) => s.replace(/\s/g, '')

export function toFields(res, mockFields) {
  const styles = mockFields.map(({ id, color, ink, accent, deep, glow }) => ({ id, color, ink, accent, deep, glow }))
  const used = new Set()
  const pickStyle = (slug) => {
    const known = styles.find((s) => s.id === SLUG_STYLE[slug] && !used.has(s.id))
    const style = known ?? styles.find((s) => !used.has(s.id)) ?? styles[used.size % styles.length]
    used.add(style.id)
    return style
  }
  const mockJobs = new Map(mockFields.flatMap((f) => f.jobs).map((j) => [norm(j.name), j]))
  return res.map((f) => {
    const style = pickStyle(f.slug)
    return {
      ...style,
      id: `f${f.id}`,
      art: style.id, // FieldIcon 그림 이름
      name: f.name,
      desc: f.description ?? '',
      jobs: f.jobs.map((j) => {
        const mock = mockJobs.get(norm(j.name))
        return { icon: '💼', desc: '', tracks: [], ...(mock && { icon: mock.icon, desc: mock.desc, tracks: mock.tracks, ncs: mock.ncs }), id: j.code, name: j.name }
      }),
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
