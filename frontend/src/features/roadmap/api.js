// 상상로드 화면 데이터 요청과 응답 변환.
// 서버 응답 형식은 backend/app/api/roadmap.py 참고.
import { apiGet } from '../../shared/api/client.js'

// 전체 8개 학기 + 직업 역량을 한 번에 받는다.
//   tracks: ['모바일소프트웨어', '빅데이터'] (이름 또는 코드)
//   jobId: 'control' 같은 프론트 직업 id 또는 NCS 직업 코드(NG0135)
//   current: 현재 학기 '3-1' (없으면 status가 null)
export const getRoadmap = ({ tracks = [], jobId, current, liberal = false } = {}) =>
  apiGet('/api/roadmap', { tracks: tracks.join(','), jobId, current, liberal })

// 한 학기만 받는다. semester: '3-2'
export const getSemester = (semester, { tracks = [], jobId, current, liberal = false } = {}) =>
  apiGet(`/api/roadmap/semesters/${semester}`, { tracks: tracks.join(','), jobId, current, liberal })

const REQUIRED = new Set(['major_required', 'major_basic', 'liberal_required'])

// 응답 → 화면에서 쓰는 학기별 과목 배열 (mocks/catalog.json과 같은 모양 + 서버 필드)
export const toCatalog = (res) =>
  res.semesters.map((s) =>
    s.courses.map((c) => ({
      name: c.name,
      credits: c.credits ?? 0,
      required: REQUIRED.has(c.displayType),
      code: c.code,
      description: c.description,
      displayType: c.displayType,
      classifications: c.classifications,
      units: c.units,
    })),
  )

// 응답 → 오른쪽 패널 NCS 목록. 서버에 '필요 과목 수(need)' 데이터가 없으면 연결 과목 수로 대신한다.
export const toNcs = (res) =>
  res.jobUnits.length ? res.jobUnits.map((u) => ({ name: u.name, need: u.need ?? u.courses.length, courses: u.courses })) : null
