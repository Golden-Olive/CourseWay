// 진로로드맵 저장소. 로드맵 하나는 직업 + 트랙 조합(set)으로 구분하고, 같은 조합을 다시 고르면 기존 항목을 갱신한다.
//   비로그인: 이 목록이 보기에 그대로 나온다(탭을 닫을 때까지만).
//   로그인: 보기 목록은 서버 기록(myRoadmaps.js)이고, 여기에는 서버가 주지 않는 by·적합도·트랙 순서를 학번별로 기억한다(localStorage).
//   항목: { by: 'job' | 'track'(어느 길로 만들었는지), jobId, job, set, tracks: [{ code, name }], score: 적합도(0~10) }
const listKey = (studentId) => `courseway.career.${studentId ?? 'guest'}`
const storageOf = (studentId) => (studentId ? localStorage : sessionStorage)
const VIEW_KEY = 'courseway.career.view'

function read(storage, key) {
  try {
    return JSON.parse(storage.getItem(key))
  } catch {
    return null // 저장값이 깨졌으면 없는 것으로 본다
  }
}

export function loadRoadmaps(studentId) {
  const list = read(storageOf(studentId), listKey(studentId))
  return Array.isArray(list) ? list : []
}

export const putFirst = (list, item) => [item, ...list.filter((r) => r.jobId !== item.jobId || r.set !== item.set)]

// 저장하고 바뀐 목록을 돌려준다(최근에 고른 것이 앞). 저장 공간이 막혀 있으면 오류를 던진다
export function saveRoadmap(studentId, item) {
  const list = putFirst(loadRoadmaps(studentId), item)
  storageOf(studentId).setItem(listKey(studentId), JSON.stringify(list))
  return list
}

// 선택창에서 고른 경로 { path, labels, seen: 로드맵까지 나왔는가 }. 새로 고치거나 다른 화면에 다녀와도 이어서 보도록 탭에만 기억한다
//   만들기('make')와 보기('list')를 따로 기억하고, 마지막에 보던 쪽을 last에 적는다: { last, make, list }
const loadViews = () => read(sessionStorage, VIEW_KEY) ?? {}
export const loadView = (view) => loadViews()[view] ?? null
export const lastView = () => (loadViews().last === 'list' ? 'list' : 'make')
export const saveView = (view, value) => sessionStorage.setItem(VIEW_KEY, JSON.stringify({ ...loadViews(), last: view, [view]: value }))
// 다른 화면(검색)에서 직업을 정해 온 경우: 열면 그 직업의 추천 1위 트랙 조합까지 골라 준다(CareerRoadmapPage)
export const openWithJob = (jobId) => saveView('make', { path: ['make', 'job'], labels: [], jobId })
export const clearView = () => sessionStorage.removeItem(VIEW_KEY)
