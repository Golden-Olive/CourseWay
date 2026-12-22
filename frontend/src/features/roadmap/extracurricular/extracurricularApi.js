import { apiGet } from '../../../shared/api/client.js'

// 비교과(나의 비교과 영역 + 사이드바) 데이터: GET /api/extracurricular?job=직업이름
//   - 로그인했으면 apiGet이 토큰을 자동으로 붙이고, 서버가 그 학생의 이수(done)·취득 점수(total)를 채운다
//   - 로그인 안 했으면 손님(done 전부 false, total 0). 학번은 보내지 않는다(서버가 토큰의 학번만 씀)
//
// 서버 응답 모양:
//   { total: 310, goal: 800,                       // 취득 비교과 점수 / 목표 점수
//     abilities: [{ id, name,                      // 이 직업과 관련된 직업공통능력만 내려온다
//       programs: [{ id, title, point, done, type, summary, applyEnd, runStart, runEnd, url }] }] }
//   (url: 프로그램 신청·상세 페이지. 말풍선의 '신청하러 가기' 버튼에서만 쓴다)
//   (날짜는 'YYYY-MM-DDTHH:mm', type은 '학습역량강화' 같은 유형 이름)
//   (서버가 더 주는 칸: doneCount = 이수한 비교과 수(추천 목록 밖 포함), donePrograms = 이수한 비교과 목록 [{ id, title, point, end }],
//    abilities[].score·competency·reason, programs[].score)
//
// 처음 고른 직업은 서버가 AI로 직업공통능력을 계산하느라 수십 초 걸릴 수 있어서 기다리는 시간을 늘린다 (다음부터는 저장된 것)
const EXTRA_TIMEOUT_MS = 90000

// 예전 목 데이터 때의 인자(studentId, fieldId)는 이제 쓰지 않지만, 부르는 쪽을 안 바꾸려고 받아만 둔다
export function getExtracurricular(job) {
  return apiGet('/api/extracurricular', { job: job.name }, { timeout: EXTRA_TIMEOUT_MS })
}

const md = (iso) => (iso ? iso.slice(5, 10).replace('-', '.') : '')

// 서버 응답 → 화면에서 쓰는 모양(날짜 글자 만들기). 이미 이수한 프로그램은 목록에서 빼고, 이수 개수는 서버 값(doneCount)을 쓴다
//   (서버 doneCount는 추천 목록 밖의 이수까지 세서 취득 점수(total)와 맞음)
export function toExtracurricular(res) {
  return {
    total: res?.total ?? 0,
    doneCount: res?.doneCount ?? 0,
    donePrograms: res?.donePrograms ?? [], // 이수한 비교과 목록 (손님이면 빈 배열)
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
