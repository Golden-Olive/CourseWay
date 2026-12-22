// 시작 화면의 추천 카드 (추천 트랙 조합 / 추천 직업 목록). /sangsang 응답을 카드 모양으로 바꾼다.
//   카드: { id, score: 0~10, reason, ... }. 서버의 score는 1위 대비 비율(1위 = 1.0)이다
import { getJobSets, getTrackJobs } from './api.js'

const MAX_CARDS = 9

// 직업 → 추천 트랙 세트. 분석 전 직업이면 끝날 때까지 기다린다(watch는 getJobSets 참고)
export const getTrackMatches = async (job, watch) =>
  (await getJobSets(job, watch))?.sets.slice(0, MAX_CARDS).map((s) => ({ id: s.set, tracks: s.tracks, kind: s.kind, score: s.score * 10, reason: s.reason }))

// 트랙 세트 → 추천 직업. 처음 고른 세트는 서버가 AI로 이유를 쓰므로, 같은 세트를 겹쳐 요청하지 않도록 요청을 기억한다
const requests = new Map()
export const getJobMatches = async (set) => {
  if (!requests.has(set)) requests.set(set, getTrackJobs(set).catch((e) => (requests.delete(set), Promise.reject(e))))
  return (await requests.get(set)).jobs.slice(0, MAX_CARDS).map((j) => ({ id: j.code, name: j.job, score: j.score * 10, reason: j.reason }))
}
