// 시작 화면의 추천 결과 (추천 트랙 조합 / 추천 직업 목록).
// 주의: 아래 두 API는 아직 백엔드에 없다. 응답 형식은 DB job_track_matches 표(backend/db/schema.sql)에 맞춘 제안이며,
//       title(핵심 요약 제목)과 job.summary(주요 분야)는 그 표에도 없는 값이다.
//   GET /recommendations/tracks?job=직업이름
//     → [{ tracks: ['AI응용학과', '빅데이터트랙'], score: 0~1, title, reason }]           추천 순위 순
//   GET /recommendations/jobs?track1=트랙이름&track2=트랙이름
//     → [{ job: { code, name, summary }, score: 0~1, title, reason }]                      추천 순위 순
import { apiGet } from '../../shared/api/client.js'

const MAX_CARDS = 9
const MAX_REASON = 85 // 추천 이유는 공백 포함 75~85자. 넘으면 카드에서 넘치지 않게 자른다

const clip = (s) => (s.length > MAX_REASON ? `${s.slice(0, MAX_REASON - 1)}…` : s)
const toCard = (m) => ({ score: m.score * 10, title: m.title ?? '', reason: clip(m.reason ?? '') })

export const getTrackMatches = async (job) =>
  (await apiGet('/api/recommendations/tracks', { job })).slice(0, MAX_CARDS).map((m) => ({ ...toCard(m), id: m.tracks.join('+'), tracks: m.tracks }))

export const getJobMatches = async ([track1, track2]) =>
  (await apiGet('/api/recommendations/jobs', { track1, track2 })).slice(0, MAX_CARDS).map((m) => ({ ...toCard(m), id: m.job.code, job: m.job }))
