import mock from '../../../mocks/extracurricularMock.json'

// 비교과(나의 비교과 영역 + 사이드바) 데이터.
//
// 서버 응답(예정) 모양:
//   { total: 310, goal: 800,                       // 취득 비교과 점수 / 목표 점수
//     abilities: [{ id, name,                      // 이 직업과 관련된 직업공통능력만 내려온다
//       programs: [{ id, title, point, done, type, summary, applyEnd, runStart, runEnd, url }] }] }
//   (url: 프로그램 신청·상세 페이지. 말풍선의 '신청하러 가기' 버튼에서만 쓴다)
//   (날짜는 'YYYY-MM-DDTHH:mm', type은 '학습역량강화' 같은 유형 이름)
//
// 아직 백엔드가 없어서 mocks/extracurricularMock.json을 돌려준다.
// API가 생기면 아래 getExtracurricular 한 함수만 바꾼다:
//   export const getExtracurricular = (job, studentId) => apiGet('/api/extracurricular', { job: job.name, studentId })
//   (apiGet은 ../../../shared/api/client.js)

// 목 전용: 직업별로 관련 능력을 걸러 주는 일은 백엔드가 할 일이라, 지금은 개발자 분야만 3개로 줄여 칸 수가 달라지는 것을 볼 수 있게 한다.
const DEV_FIELD_ABILITIES = ['digital', 'problem', 'numeracy']

export function getExtracurricular(job, studentId, fieldId) {
  const guest = !studentId
  const abilities = mock.abilities
    .filter((a) => fieldId !== 'dev' || DEV_FIELD_ABILITIES.includes(a.id))
    .map((a) => ({ ...a, programs: a.programs.map((p) => (guest ? { ...p, done: false } : p)) }))
  return Promise.resolve({ total: guest ? 0 : mock.total, goal: mock.goal, abilities })
}

const md = (iso) => (iso ? iso.slice(5, 10).replace('-', '.') : '')

// 서버 응답 → 화면에서 쓰는 모양(날짜 글자 만들기). 이미 이수한 프로그램은 목록에서 빼고 개수(doneCount)만 센다
export function toExtracurricular(res) {
  const done = (res?.abilities ?? []).flatMap((a) => (a.programs ?? []).filter((p) => p.done).map((p) => p.id))
  return {
    total: res?.total ?? 0,
    doneCount: new Set(done).size, // 한 프로그램이 여러 능력에 있어도 한 번만 센다
    goal: res?.goal ?? 0,
    abilities: (res?.abilities ?? []).map((a) => ({
      id: a.id,
      name: a.name,
      programs: (a.programs ?? []).filter((p) => !p.done).map((p) => ({
        ...p,
        applyText: p.applyEnd ? `~${md(p.applyEnd)}` : '',
        runText: p.runStart || p.runEnd ? `${md(p.runStart)} – ${md(p.runEnd)}` : '',
      })),
    })),
  }
}
