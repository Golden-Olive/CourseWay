// 브라우저 방문 기록을 화면 전환에 맞춰 쌓는다. 기록 한 칸 = 화면 한 장: { page, detail, chat }
//   page: 'start' | 'roadmap' | 'careerMake'(진로로드맵 만들기) | 'careerList'(진로로드맵 보기) | 'guide' | 'search' | 'jobAnalysis', detail: 펼친 학기 번호, chat: 보고 있던 대화 id
//   주소(URL)는 바꾸지 않고 history의 state만 쓴다. 서버 쪽 라우팅 설정이 필요 없고, 새로고침 복원은 sessionStorage가 맡는다
const KEY = 'courseway'

export const navView = () => window.history.state?.[KEY] ?? {}

// 첫 화면: 기록을 쌓지 않고 지금 칸에 적어 둔다
export function initNav(view) {
  window.history.replaceState({ ...window.history.state, [KEY]: view }, '')
}

// 새 칸을 쌓는다 (뒤로가기로 지금 화면에 돌아올 수 있다)
export function pushNav(patch) {
  window.history.pushState({ ...window.history.state, [KEY]: { ...navView(), ...patch } }, '')
}

// 지금 칸을 고쳐 쓴다 (뒤로가기 한 번에 이전 화면으로 가야 할 때)
export function replaceNav(patch) {
  window.history.replaceState({ ...window.history.state, [KEY]: { ...navView(), ...patch } }, '')
}

// 뒤로·앞으로 갔을 때 그 칸의 내용을 알려 준다
export function onNav(fn) {
  const handle = (e) => fn(e.state?.[KEY] ?? {})
  window.addEventListener('popstate', handle)
  return () => window.removeEventListener('popstate', handle)
}
