// 비교과 자료(GET /api/extracurricular)를 진로로드맵의 이수한 비교과·추천 비교과에서 쓰는 모양으로 바꾼다
//   비교과 한 개: { id, name, kind, type, point, summary, apply, run, url }  (kind: 유형 색 이름, apply·run: 화면에 쓰는 날짜 글자)
import { PROGRAM_TYPES, typeInfo } from '../roadmap/extracurricular/programTypes.js'

const LABELS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2', '4-1', '4-2']

// '[2026-2학기] 2026학년도 겨울방학 D-School' → '겨울방학 D-School' (앞에 겹쳐 적힌 연도·학기를 뺀다)
const nameOf = (title) => title.replace(/^\s*\[\d{4}-[12]학기\]\s*/, '').replace(/^\d{4}(학년도(\s*[12]학기)?|-[12](학기)?)\s+/, '')

const dot = (iso) => iso.slice(0, 10).replaceAll('-', '.')
// '2027.01.18 – 01.21'. 같은 해면 뒤 연도를 줄이고, 하루면 날짜 하나만 쓴다
function period(start, end) {
  const [a, b] = [start, end].map((v) => (v ? dot(v) : ''))
  if (!a || !b || a === b) return a || b
  return `${a} – ${a.slice(0, 4) === b.slice(0, 4) ? b.slice(5) : b}`
}

const toProgram = (p) => ({
  id: p.id, name: nameOf(p.title), kind: p.type ? typeInfo(p.type).key : null, type: p.type, point: p.point, summary: p.summary ?? '',
  apply: p.applyEnd ? `~ ${dot(p.applyEnd)}` : '', run: period(p.runStart, p.runEnd ?? p.end), url: /^https?:\/\//.test(p.url ?? '') ? p.url : null,
})

// 이수한 비교과를 들은 학기에 놓는다. 학기는 서버가 계산한 값(studentTerm)이고, 없는 것은 unplaced로 센다
export function toProgramPlan({ donePrograms = [] }) {
  const termOf = (p) => p.studentTerm && `${p.studentTerm.year}-${p.studentTerm.semester}`
  const semesters = LABELS.map((label) => ({ label, programs: donePrograms.filter((p) => termOf(p) === label).map(toProgram) }))
  return { semesters, unplaced: donePrograms.filter((p) => !LABELS.includes(termOf(p))).length }
}

// 신청 마감이 지났는가. 마감 시각은 한국 시간('2026-12-31T09:00')이고, 없으면 지나지 않은 것으로 본다
//   서버는 자료를 모을 때의 상태가 '마감'인 것만 빼므로, 그 뒤에 마감된 것은 여기서 뺀다
const isClosed = (p, now) => !!p.applyEnd && Date.parse(`${p.applyEnd.slice(0, 16)}+09:00`) < now

// 분야(직업공통능력)별 추천. 순서는 서버가 준 추천 점수 순이고, 이미 이수한 것과 신청이 마감된 것은 뺀다
export const toAreas = ({ abilities = [] }, now = Date.now()) =>
  abilities.map((a) => ({ id: a.id, name: a.name, programs: a.programs.filter((p) => !p.done && !isClosed(p, now)).map(toProgram) }))

// '비교과 유형 보기'의 항목. 화면에 없는 유형은 누를 수 없다
export const typeFilters = (programs) => PROGRAM_TYPES.map((t) => ({ key: t.key, label: t.type, disabled: !programs.some((p) => p.kind === t.key) }))
