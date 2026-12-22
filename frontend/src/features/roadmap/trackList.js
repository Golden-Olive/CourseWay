// 트랙 선택 화면의 구분(학부·단과대)과 트랙·학과.
//   고를 수 있는 목록은 서버(GET /sangsang/tracks)에서 받고, 서버가 주지 않는 소속만 backend/input/hansung_depts_tracks.csv를 옮겨 둔 표로 붙인다.
import { byName } from '../../shared/sort.js'

const GROUPS = {
  컴퓨터공학부: ['V021', 'V022', 'V023', 'V024'],
  기계전자공학부: ['V031', 'V035', 'V036', 'V037'],
  산업시스템공학부: ['V074', 'V076'],
  창의융합대학: ['Y030', 'Y040', 'Y050'],
  ICT디자인학부: ['T022', 'T029'],
  글로벌인재대학: ['O060'],
}
const OTHER = '기타' // 소속을 모르는 항목(CSV의 '미분류')
const groupOf = (code) => Object.keys(GROUPS).find((g) => GROUPS[g].includes(code)) ?? OTHER

// 응답 → [{ name: 구분, tracks: [{ code, name, isDept }] }]. '기타'는 맨 뒤
export function toTrackGroups(res) {
  const groups = new Map()
  for (const t of [...res.tracks.map((t) => ({ ...t, isDept: false })), ...res.departments.map((t) => ({ ...t, isDept: true }))]) {
    const name = groupOf(t.code)
    groups.set(name, [...(groups.get(name) ?? []), t])
  }
  return [...groups]
    .map(([name, tracks]) => ({ name, tracks: tracks.sort(byName) }))
    .sort((a, b) => (a.name === OTHER) - (b.name === OTHER) || byName(a, b))
}

// 고른 트랙들 → 서버에 보내는 세트 값
export const toSet = (tracks) => tracks.map((t) => t.code).sort().join(',')

// 제목에 쓰는 짧은 이름: '빅데이터트랙' → '빅데이터', 'AI응용학과' → 'AI응용'
export const shortTrack = (name) => name.replace(/(트랙|학과)$/, '')
