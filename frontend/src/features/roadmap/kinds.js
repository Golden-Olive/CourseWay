// 이수구분 표시 규칙. 값은 서버(/roadmap 응답의 kinds, backend/input/courses.json 기준)에서 받는다.
//   kind = { track: 0 | 1 | null, type: '전필' }  (track: 직업 추천 트랙 번호, 교양이거나 추천 트랙 밖이면 null)
const FILLED = new Set(['전필', '전기'])
export const isFilled = (type) => FILLED.has(type)
const MAJOR = new Set(['전필', '전기', '전선'])
export const isMajor = (type) => MAJOR.has(type)

// 학기 상세 카드의 이수구분 딱지 CSS 이름 (roadmap.css .d-type.*)
const KIND_CLASS = {
  전필: 'major_required', 전기: 'major_basic', 전선: 'major_elective',
  교필: 'liberal_required', 선필교: 'liberal_elective', 일교: 'liberal_elective', 일선: 'free_elective',
}
export const kindClass = (type) => KIND_CLASS[type] ?? 'free_elective'

// 목록에서 과목을 늘어놓는 순서: 전필(전기 포함) → 전선 → 교필 → 그 밖의 교양·일선
export const KIND_RANK = { 전필: 0, 전기: 0, 전선: 1, 교필: 2, 선필교: 3, 일교: 3, 일선: 3 }

// 학생 수강 기록(POST /students/courses의 category) → 이수구분. 서버 로드맵에 없는 과목(이미 들은 과목)에만 쓴다.
const FROM_CATEGORY = {
  '전공지정(전필)': '전필', 전공기초: '전기', 전공선택: '전선',
  필수교양: '교필', 선택필수교양: '선필교', 일반교양: '일교', 일반선택: '일선',
}
export const kindsFromCategory = (category) => (FROM_CATEGORY[category] ? [{ track: null, type: FROM_CATEGORY[category] }] : [])
