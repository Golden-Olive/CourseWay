// 교과 로드맵에 놓을 과목: 추천 과목(서버 로드맵)과 학생이 들은 과목(수강 기록)을 합친다.
//   state: 'done' 추천 · 이수 / 'todo' 추천 · 이수 전 / 'extra' 추천 외 · 이수. 수강 중인 과목은 이수로 본다
//   추천 과목을 다른 학기에 들었으면 실제로 들은 학기에 한 번만 놓는다
import { isFilled, isMajor, KIND_RANK, kindsFromCategory } from '../roadmap/kinds.js'

const LABELS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2', '4-1', '4-2']
const STATE_RANK = { done: 0, todo: 1, extra: 2 }

// 같은 과목인지 비교하는 이름 (상상로드 RoadmapPage의 courseKey, 백엔드 same_course_key와 같은 규칙)
const courseKey = (name) => {
  const key = name.replace(/\s+/g, '').toLowerCase().replace(/(.)(및실습|실습)$/, '$1')
  return key.startsWith('영어커뮤니케이션') ? key.replace(/[ⅰⅱⅲⅳ]+$/, '') : key
}

// tracks: 고른 순서의 트랙 [{ code, name }] (앞이 1트랙), records: 수강 기록(api.js toRecords)
export function toCoursePlan({ road, jobSets }, tracks, records) {
  const evidence = jobSets.sets.find((s) => s.set === road.set)?.evidence ?? []
  const kind = (trackName, type) => ({ track: tracks.findIndex((t) => t.name === trackName), type })
  // 이 조합의 추천 근거에 적힌 이수구분. 두 트랙에 모두 있는 과목이면 둘 다 나온다
  const evidenceKinds = (code) => evidence.filter((e) => e.course_code === code).map((e) => kind(e.track, e.isu_type))

  const recommendedKinds = (c) => {
    if (c.reason === '교양필수') return [{ track: null, type: '교필' }]
    const [, name, type] = c.reason.match(/^(.+) (전필|전기|전선)$/) ?? []
    return cleanKinds([...(name ? [kind(name, type)] : []), ...evidenceKinds(c.code)])
  }
  const recordKinds = (r) => {
    const found = cleanKinds(evidenceKinds(r.code))
    if (found.length) return found
    // 트랙 전용 과목은 과목 코드가 트랙 코드로 시작한다 (V021003 → V021)
    const track = tracks.findIndex((t) => r.code.startsWith(t.code))
    return kindsFromCategory(r.category).map((k) => (isMajor(k.type) && track >= 0 ? { ...k, track } : k))
  }

  const recommended = road.semesters.flatMap((s) => s.courses.map((c) => ({ ...c, semester: s.semester, kinds: recommendedKinds(c) })))
  const recommendedOf = (r) => recommended.find((c) => c.code === r.code) ?? recommended.find((c) => courseKey(c.name) === courseKey(r.name))
  const taken = new Set()
  const rows = records.map((r) => {
    const c = recommendedOf(r)
    if (c) taken.add(c)
    return {
      semester: r.semester, code: r.code, name: r.name, credits: r.credits, inProgress: r.inProgress,
      state: c ? 'done' : 'extra', kinds: c?.kinds.length ? c.kinds : recordKinds(r), description: r.description || c?.description || '',
    }
  })
  for (const c of recommended)
    if (!taken.has(c)) rows.push({ semester: c.semester, code: c.code, name: c.name, credits: c.credit, inProgress: false, state: 'todo', kinds: c.kinds, description: c.description ?? '' })

  const kindRank = (c) => Math.min(9, ...c.kinds.map((k) => KIND_RANK[k.type] ?? 9))
  return LABELS.map((label) => ({
    label,
    courses: rows.filter((c) => c.semester === label).sort((a, b) => STATE_RANK[a.state] - STATE_RANK[b.state] || kindRank(a) - kindRank(b)),
  }))
}

// 고른 트랙에 없는 구분과 겹치는 구분을 뺀다
const cleanKinds = (kinds) => [...new Map(kinds.filter((k) => k.type && k.track !== -1).map((k) => [`${k.track}${k.type}`, k])).values()]

// 이수구분 보기의 항목. 전공기초(전기)는 전필, 일반교양은 일반선택에 넣는다(상상로드 범례와 같은 묶음)
const GROUP = { 교필: 'gp', 선필교: 'ge', 일교: 'il', 일선: 'il' }
const kindKey = ({ track, type }) => (isMajor(type) ? (track === null ? null : `t${track + 1}${isFilled(type) ? 'f' : 'o'}`) : (GROUP[type] ?? null))
export const hasKind = (course, key) => course.kinds.some((k) => kindKey(k) === key)

const trackLabel = (tracks, i) => (tracks.length > 1 ? `${i + 1}트랙` : '학과')
export const kindFilters = (tracks) => [
  ...tracks.flatMap((_, i) => [
    { key: `t${i + 1}f`, label: `${trackLabel(tracks, i)} 전필` },
    { key: `t${i + 1}o`, label: `${trackLabel(tracks, i)} 전선` },
  ]),
  { key: 'gp', label: '교양필수' },
  { key: 'ge', label: '선택필수' },
  { key: 'il', label: '일반선택' },
]

// 과목 설명에 적는 이수구분 [{ key, label }]. key는 이수구분 보기와 같은 색을 쓰기 위한 값.
//   어느 트랙인지 모르는 전공은 색이 없지만(key null), 전기는 1트랙 전필 색을 쓴다
const TYPE_NAME = { 교필: '교양필수', 선필교: '선택필수', 일교: '일반교양', 일선: '일반선택' }
export const kindLabels = (kinds, tracks) =>
  kinds.map((k) => ({
    key: kindKey(k) ?? (k.type === '전기' ? 't1f' : null),
    label: isMajor(k.type) ? `${k.track === null ? '전공' : trackLabel(tracks, k.track)} ${k.type}` : TYPE_NAME[k.type],
  }))
