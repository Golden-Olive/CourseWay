// 로그인한 학생의 로드맵 기록 (백엔드 app/server/api/routers/user_roadmaps.py). 누구의 것인지는 서버가 토큰에서 읽는다
//   hash: 직업 + 트랙 조합마다 정해진 64자 값. GET /sangsang/roadmap 응답의 roadmap_hash와 같다
//   기록 만들기는 따로 없다. 로그인하고 GET /sangsang/roadmap을 받으면 서버가 자동으로 남긴다
import { apiGet, apiPut } from '../../shared/api/client.js'
import { findJobByName } from './columns.js'

const BASE = '/api/students/me/roadmaps'

// 연 로드맵 목록(최근에 연 순) → [{ hash, job: 직업 이름, set: 'V021,V022', selectedCourses, createdAt, lastOpenedAt }]
export const getMyRoadmaps = () => apiGet(BASE)

// 고른 과목 → { hash, job, set, courses: [{ code, name, credits }] | null }. null이면 고친 적 없음(전체 선택)
export const getMyCourses = (hash) => apiGet(`${BASE}/${hash}/courses`)

// 고른 과목 저장. codes: 학수번호 배열(빈 배열은 전부 해제), null이면 전체 선택으로 되돌린다. 응답 본문은 없다
export const putMyCourses = (hash, codes) => apiPut(`${BASE}/${hash}/courses`, { courses: codes })

// 서버 목록 → 보기에서 쓰는 항목 { hash, jobId, job, set, tracks }. 직업 코드와 트랙 이름은 서버 목록에 없어 분야·트랙 자료에서 찾는다
export function toItems(list, fields, groups) {
  const names = new Map(groups.flatMap((g) => g.tracks).map((t) => [t.code, t.name]))
  return list.map((r) => ({
    hash: r.hash, jobId: findJobByName(fields, r.job)?.id ?? r.job, job: r.job, set: r.set,
    tracks: r.set.split(',').map((code) => ({ code, name: names.get(code) ?? code })),
  }))
}

export const itemKey = (r) => `${r.jobId}|${r.set}`

// 서버 목록에 이 브라우저가 기억하는 값(시작한 길 by, 적합도, 1·2트랙 순서)을 붙인다. 서버는 이 값을 주지 않는다
//   made: 이 브라우저에서 만든 로드맵, opened: 목록을 받은 뒤에 열어 서버에 기록된 것의 itemKey 집합
export function mergeItems(items, made, opened) {
  const notes = new Map(made.map((m) => [itemKey(m), m]))
  const known = new Set(items.map(itemKey))
  return [...made.filter((m) => opened.has(itemKey(m)) && !known.has(itemKey(m))), ...items.map((r) => ({ ...r, by: 'job', ...notes.get(itemKey(r)) }))]
}
