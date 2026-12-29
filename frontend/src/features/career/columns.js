// 선택창의 단(column) 규칙. 고른 경로(path: 각 단에서 고른 값의 배열)와 받아 둔 데이터로 다음 단을 정한다.
//   만들기 → 직업 → 분야 → 직업 → 추천 트랙 조합
//   만들기 → 트랙 → 학부 (1트랙) → 1트랙 → 학부 (2트랙) → 2트랙 → 추천 직업 (학과면 2트랙 없이 바로 추천 직업)
//   보기 → 직업|트랙 → 직업 → 트랙 조합
// 단: { head, note, w: 너비(px, 1440 기준), need: 필요한 자료 이름, fill: 없어도 줄은 나오는 자료 이름들, rows, empty: 줄이 없을 때의 안내,
//       bars: 적합도 막대를 그리는가, reasons: 목록 아래에 추천 이유를 쓰는가, brief: 접힌 줄에서는 빼는가 }
// 줄: { id, label, note, score(0~10), reason, ... }
import { shortTrack, toSet } from '../roadmap/trackList.js'

export const setName = (tracks) => (tracks.length > 1 ? tracks.map((t) => shortTrack(t.name)).join(' + ') : tracks[0].name)

// 처음 두 단, 학부 두 단, 트랙 두 단은 각각 너비가 같다
const FIRST_W = 72
const DEPT_W = 128
const TRACK_W = 184

const BY = [
  { id: 'job', label: '직업' },
  { id: 'track', label: '트랙' },
]
const byScore = (x, y) => (y.score ?? -1) - (x.score ?? -1) // 적합도가 높은 순
const allTracks = (groups) => groups.flatMap((g) => g.tracks)
export const findJobByName = (fields, name) => fields.flatMap((f) => f.jobs).find((j) => j.name === name)
const uniqBy = (list, key) => [...new Map(list.map((v) => [key(v), v])).values()]

// res: { [자료 이름]: { status: 'loading' | 'ready' | 'failed', data } }, saved: 보기에 나올 로드맵 { list, need: 목록을 받는 자료 이름(비로그인이면 없음) }
// 더 고를 것이 없으면 null
export function columnOf(path, res, saved) {
  const n = path.length
  if (n === 0) return { head: '로드맵', w: FIRST_W, rows: [{ id: 'make', label: '만들기' }, { id: 'list', label: '보기' }] }
  return path[0] === 'list' ? listColumn(path, res, saved) : path[1] === 'track' ? trackColumn(path, res) : jobColumn(path, res)
}

function listColumn([, by, jobId], res, { list: saved, need }, n = jobId ? 3 : by ? 2 : 1) {
  if (n === 1) {
    // 개수는 저장한 로드맵 수가 아니라 직업 수. 한 직업에 트랙 조합이 여러 개여도 1개로 센다
    const jobsOf = (by) => new Set(saved.filter((s) => s.by === by).map((s) => s.jobId)).size
    const rows = saved.length ? BY.map((b) => ({ ...b, note: `${jobsOf(b.id)}개` })) : []
    return { head: '구분', w: rows.length ? 200 : 320, need, rows, empty: '저장한 로드맵이 없어요', canMake: true }
  }
  const mine = saved.filter((s) => s.by === by)
  if (n === 2) {
    const rows = uniqBy(mine, (s) => s.jobId).map((s) => ({ id: s.jobId, label: s.job, note: `${mine.filter((m) => m.jobId === s.jobId).length}개` }))
    return { head: '직업', w: 392, need, rows, empty: '저장한 로드맵이 없어요' }
  }
  const list = mine.filter((s) => s.jobId === jobId)
  return {
    head: '트랙 조합', w: 520, need, last: true, bars: true, fill: list.filter((s) => s.score === undefined).map(scoreSource),
    // 적합도가 높은 순. 같으면 최근에 고른 것이 앞에 온다
    rows: list
      .map((s) => ({ id: s.set, label: setName(s.tracks), tracks: s.tracks, score: s.score ?? findScore(s, res) }))
      .sort(byScore),
  }
}

// 적합도 없이 저장된 항목은, 만들 때 본 추천 결과에서 적합도를 찾는다
const scoreSource = (s) => (s.by === 'track' ? `jobs:${s.set}` : `sets:${s.job}`)
function findScore(s, res) {
  const data = ready(res, scoreSource(s))
  const found = s.by === 'track' ? data?.find((j) => j.code === s.jobId) : data?.sets.find((c) => c.set === s.set)
  return found && found.score * 10
}

const ready = (res, key) => (res[key]?.status === 'ready' ? res[key].data : null)

function jobColumn(path, res) {
  const n = path.length
  if (n === 1) return { head: '기준', w: FIRST_W, rows: BY }
  const fields = ready(res, 'fields') ?? []
  if (n === 2) return { head: '분야', w: 196, need: 'fields', rows: fields.map((f) => ({ id: f.id, label: f.name })), empty: '등록된 분야가 없어요' }
  const jobs = fields.find((f) => f.id === path[2])?.jobs ?? []
  if (n === 3) return { head: '직업', note: `${jobs.length}개`, w: 292, need: 'fields', rows: jobs.map((j) => ({ id: j.id, label: j.name })), empty: '등록된 직업이 없어요' }
  const job = jobs.find((j) => j.id === path[3])
  const need = job ? `sets:${job.name}` : 'fields'
  const sets = (job && ready(res, need)?.sets) || []
  return {
    head: '추천 트랙 조합', w: 484, need, last: true, bars: true, reasons: true, empty: '추천할 트랙 조합을 찾지 못했어요',
    rows: sets.map((s) => ({ id: s.set, label: setName(s.tracks), tracks: s.tracks, score: s.score * 10, reason: s.reason })).sort(byScore),
  }
}

function trackColumn(path, res) {
  const n = path.length
  const groups = ready(res, 'tracks') ?? []
  const deptColumn = (nth, list) => ({ head: `학부 (${nth}트랙)`, w: DEPT_W, need: 'tracks', brief: true, rows: list.map((g) => ({ id: g.name, label: g.name })), empty: '등록된 트랙이 없어요' })
  const tracksOf = (name) => groups.find((g) => g.name === name)?.tracks ?? []
  const rowOf = (t) => ({ id: t.code, label: t.name })
  if (n === 2) return deptColumn(1, groups)
  if (n === 3) {
    const mine = tracksOf(path[2])
    const onlyDept = mine.length > 0 && mine.every((t) => t.isDept)
    return { head: onlyDept ? '학과' : '1트랙', w: onlyDept ? 300 : TRACK_W, need: 'tracks', rows: mine.map(rowOf), empty: '등록된 트랙이 없어요' }
  }
  const first = allTracks(groups).find((t) => t.code === path[3])
  if (!first?.isDept && n < 6) {
    // 2트랙이 될 수 있는 것만: 학과와 이미 고른 1트랙은 뺀다
    const seconds = (list) => list.filter((t) => !t.isDept && t.code !== path[3])
    if (n === 4) return deptColumn(2, groups.filter((g) => seconds(g.tracks).length))
    return { head: '2트랙', w: TRACK_W, need: 'tracks', rows: seconds(tracksOf(path[4])).map(rowOf), empty: '등록된 트랙이 없어요' }
  }
  const tracks = pickedTracks(path, groups)
  const need = tracks ? `jobs:${toSet(tracks)}` : 'tracks'
  const jobs = (tracks && ready(res, need)) || []
  return {
    head: '추천 직업', w: first?.isDept ? 632 : 420, need, last: true, bars: true, reasons: true, empty: '추천할 직업을 찾지 못했어요',
    rows: jobs.map((j) => ({ id: j.code, label: j.job, score: j.score * 10, reason: j.reason })).sort(byScore),
  }
}

// 트랙 길에서 고른 트랙·학과를 고른 순서(1트랙, 2트랙)대로. 덜 골랐으면 null
function pickedTracks(path, groups) {
  const find = (code) => allTracks(groups).find((t) => t.code === code)
  const first = find(path[3])
  if (!first) return null
  if (first.isDept) return [first]
  const second = find(path[5])
  return second ? [first, second] : null
}

// 지금까지 고른 경로에서 보여 줄 단들. 끝까지 골랐으면 done
export function columnsOf(path, res, saved) {
  const cols = []
  for (let i = 0; i <= path.length; i++) {
    const col = columnOf(path.slice(0, i), res, saved)
    cols.push(col)
    if (col.last) break
  }
  return { cols, done: path.length === cols.length }
}

// 끝까지 고른 경로 → 로드맵 하나 { by, jobId, job, set, tracks, score }. 자료를 아직 받는 중이면 null
export function selectionOf(path, cols, res, saved) {
  const row = (i) => cols[i]?.rows.find((r) => r.id === path[i])
  const last = row(path.length - 1)
  if (!last || !cols[path.length - 1].last) return null
  if (path[0] === 'list') return saved.list.find((s) => s.jobId === path[2] && s.set === last.id) ?? null
  if (path[1] === 'job') return { by: 'job', jobId: path[3], job: row(3).label, set: last.id, tracks: last.tracks, score: last.score }
  const tracks = pickedTracks(path, ready(res, 'tracks') ?? [])
  return tracks && { by: 'track', jobId: last.id, job: last.label, set: toSet(tracks), tracks: tracks.map(({ code, name }) => ({ code, name })), score: last.score }
}

// 접힌 줄에서 강조할 key(직업 + 트랙 조합)가 시작하는 자리
export const keyStart = (path) => (path[0] === 'list' ? 2 : 3)
