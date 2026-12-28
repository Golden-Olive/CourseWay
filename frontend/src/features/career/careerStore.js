// 진로로드맵 저장소. 로드맵 하나는 직업 + 트랙 조합(set)으로 구분하고, 같은 조합을 다시 고르면 기존 항목을 갱신한다.
//   지금은 브라우저에 저장한다(로그인: localStorage에 학번별로, 비로그인: 탭을 닫을 때까지만).
//   서버 저장 API가 생기면 loadRoadmaps·saveRoadmap만 바꾸면 된다.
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

// 저장하고 바뀐 목록을 돌려준다(최근에 고른 것이 앞). 저장 공간이 막혀 있으면 오류를 던진다
export function saveRoadmap(studentId, item) {
  const rest = loadRoadmaps(studentId).filter((r) => r.jobId !== item.jobId || r.set !== item.set)
  const list = [item, ...rest]
  storageOf(studentId).setItem(listKey(studentId), JSON.stringify(list))
  return list
}

// 선택창에서 고른 경로 { path, labels, shut }. 새로 고치거나 다른 화면에 다녀와도 이어서 보도록 탭에만 기억한다
export const loadView = () => read(sessionStorage, VIEW_KEY)
export const saveView = (view) => sessionStorage.setItem(VIEW_KEY, JSON.stringify(view))
export const clearView = () => sessionStorage.removeItem(VIEW_KEY)
