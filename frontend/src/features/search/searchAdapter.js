// 서버 응답(POST /search) → 검색 화면이 쓰는 답 형태
//   { text: [{t, em}], cards: [화면용 카드], followUps: [], sources: [], context, route }
// 화면용 카드 kind
//   - semesters : 학기 칸 (학년 추천 과목, 전체 로드맵)
//   - groups    : 묶음 칸 (트랙 과목: 이수구분별)
//   - course    : 과목 정보
//   - jobs      : 직업 추천
const ROADMAP_LINK = '상상로드에서 전체 보기'

const course = (c) => ({ name: c.name, tag: c.tag || '' })

function toCard(card) {
  const d = card.data
  switch (card.type) {
    case 'semester_courses':
      return {
        kind: 'semesters',
        title: d.title,
        link: ROADMAP_LINK,
        semesters: d.semesters.map((s) => ({ term: s.term, courses: s.courses.map(course) })),
      }
    case 'roadmap':
      return {
        kind: 'semesters',
        title: `${d.job.name} 로드맵 · 총 ${d.total_credits}학점`,
        link: ROADMAP_LINK,
        wide: true,
        semesters: d.semesters.map((s) => ({ term: s.term, courses: s.courses.map(course) })),
      }
    case 'track_courses':
      return {
        kind: 'groups',
        title: `${d.track} 과목`,
        groups: d.groups.map((g) => ({
          label: g.category,
          courses: g.courses.map((c) => ({ name: c.name, tag: c.semester || '' })),
        })),
      }
    case 'course_info':
      return {
        kind: 'course',
        title: `${d.name}${d.credits ? ` · ${d.credits}학점` : ''}`,
        semesters: d.semesters,
        tracks: d.tracks.map((t) => ({ name: t.track, tag: t.tag || t.category })),
        prerequisites: d.prerequisites,
        description: d.description,
      }
    case 'job_list':
      return {
        kind: 'jobs',
        title: '추천 직업',
        jobs: d.jobs.map((j) => ({ name: j.name, field: j.field, reason: j.reason, duties: j.duties })),
      }
    default:
      return null // choice(되묻기)는 이어서 물어보기 버튼으로 보여 준다
  }
}

export function toAnswer(res) {
  return {
    text: res.text?.length ? res.text : [{ t: res.answer }],
    cards: (res.cards ?? []).map(toCard).filter(Boolean),
    followUps: res.follow_ups ?? [],
    sources: (res.sources ?? []).filter((s) => s.kind !== 'db'),
    context: res.context ?? null,
    route: res.route,
  }
}

// mocks/searchAnswers.json 형식(recommend) → 같은 답 형태 (서버가 꺼져 있을 때 데모용)
export function fromMock(mock) {
  return {
    text: mock.text,
    cards: mock.recommend ? [{ kind: 'semesters', ...mock.recommend }] : [],
    followUps: mock.followUps ?? [],
    sources: [],
    context: null,
    route: 'mock',
  }
}

// 서버 오류일 때 보여 줄 답
export function errorAnswer(message) {
  return { text: [{ t: message }], cards: [], followUps: [], sources: [], context: null, route: 'error' }
}
