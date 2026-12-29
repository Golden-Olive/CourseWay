// 서버 응답(POST /search) → 검색 화면이 쓰는 답 형태
//   { text: [{t, em}], cards: [화면용 카드], followUps: [], sources: [], context, route }
// 화면용 카드 kind
//   - semesters : 학기 칸 (학년 추천 과목, 전체 로드맵)
//   - groups    : 묶음 칸 (트랙 과목: 이수구분별)
//   - course    : 과목 정보 (이름이 같아도 학수번호마다 따로: variants)
//   - jobs      : 직업 추천
//   - profile   : 직업 정보, 직무 정보 (설명 + 묶음 칸: 직무·트랙·능력단위·과목)
//   - building  : 로드맵 만드는 중 (화면이 직업 분석 → 1위 세트 로드맵을 실제로 만들고, 다 되면 같은 질문을 다시 물음)
//   - programs  : 비교과 목록 (직업 기준이면 직업공통능력 영역별 묶음, 아니면 묶음 하나)
// job({ code, name })이 있는 카드는 '진로로드맵에서 전체 보기'를 누르면 그 직업을 고른 상태로 진로로드맵을 연다
const ROADMAP_LINK = '진로로드맵에서 전체 보기'

const NO_BREAK_HYPHEN = '\u2060-\u2060' // 날짜가 붙임표에서 줄이 나뉘지 않게 한다

const course = (c) => ({ name: c.name, tag: c.tag || '' })

function toCard(card) {
  const d = card.data
  switch (card.type) {
    case 'semester_courses':
      return {
        kind: 'semesters',
        title: d.title,
        job: d.job,
        link: ROADMAP_LINK,
        semesters: d.semesters.map((s) => ({ term: s.term, courses: s.courses.map(course) })),
      }
    case 'roadmap':
      return {
        kind: 'semesters',
        title: `${d.job.name} 로드맵`,
        sub: `총 ${d.total_credits}학점`,
        job: d.job,
        link: ROADMAP_LINK,
        semesters: d.semesters.map((s) => ({ term: s.term, courses: s.courses.map(course) })),
      }
    case 'roadmap_building':
      return {
        kind: 'building',
        title: `${d.job.name} 로드맵`,
        sub: (d.tracks ?? []).join(' + '),
        job: d.job,
        link: ROADMAP_LINK,
      }
    case 'program_list':
      return {
        kind: 'programs',
        title: d.title,
        job: d.job ?? null,
        link: d.job ? ROADMAP_LINK : '',
        groups: d.groups.map((g) => ({
          label: g.label,
          programs: g.programs.map((p) => ({
            id: p.id,
            title: p.title,
            url: p.url,
            point: p.point,
            meta: [p.type, p.applyEnd && `신청 마감 ${p.applyEnd.replaceAll('-', NO_BREAK_HYPHEN)}`].filter(Boolean).join(' · '),
          })),
        })),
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
        title: d.group ? `${d.name} 관련 과목` : d.name,
        sub: d.picked_by
          ? `${d.picked_by} 기준 (같은 이름 과목 ${d.total}개 중 ${d.variants.length}개)`
          : d.group ? `${d.variants.length}개` : d.variants.length > 1 ? `${d.variants.length}개 · 개설 트랙마다 달라요` : '',
        variants: d.variants.map((v) => ({
          key: v.code,
          label: d.group || d.variants.length > 1 ? v.label : '',
          sub: `${v.code}${v.credits ? ` · ${v.credits}학점` : ''}`,
          semesters: v.semesters,
          tracks: v.tracks.map((t) => ({ name: t.track, tag: t.tag || t.category })),
          prerequisites: v.prerequisites,
          description: v.description,
        })),
      }
    case 'job_list':
      return {
        kind: 'jobs',
        title: '추천 직업',
        jobs: d.jobs.map((j) => ({ name: j.name, field: j.field, reason: j.reason, duties: j.duties })),
      }
    case 'job_info':
      return {
        kind: 'profile',
        title: d.name,
        sub: d.field,
        description: d.description,
        rows: [
          { label: '직무', items: d.duties },
          { label: '추천 트랙', items: d.tracks },
        ],
        courses: { label: '관련 과목', items: d.courses.map((n) => ({ name: n, tag: '' })) },
        job: { code: d.code, name: d.name },
        link: ROADMAP_LINK,
      }
    case 'duty_info':
      return {
        kind: 'profile',
        title: `${d.name} 직무`,
        sub: d.path.join(' › '),
        rows: [
          { label: '능력단위', items: d.units },
          { label: '관련 직업', items: d.jobs },
        ],
        courses: { label: '관련 과목 기여도', items: d.courses },
      }
    default:
      return null // choice(되묻기)는 '이어서 질문하기' 버튼으로 보여 준다
  }
}

// 앞 질문에서 이어받은 값을 알려 주는 말 (예: "앞 질문의 웹 개발자 · 2학년 기준")
function inheritedNote(inherited) {
  const parts = Object.entries(inherited ?? {}).map(([k, v]) => (k === 'year' ? `${v}학년` : k === 'term' ? `${v}학기` : v))
  return parts.length ? [{ t: `  (앞 질문의 ${parts.join(' · ')} 기준)` }] : []
}

export function toAnswer(res) {
  return {
    text: [...(res.text?.length ? res.text : [{ t: res.answer }]), ...inheritedNote(res.inherited)],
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
