// 상상로드 튜토리얼 단계 데이터. 단계를 추가·수정·삭제하려면 이 배열만 고치면 된다. 순서는 바깥 요소 → 안쪽 요소.
//   sel: 비출 요소의 CSS 선택자. 배열이면 찾은 요소들을 모두 감싸는 영역을 비춘다. 화면에서 못 찾으면 그 단계는 건너뛴다
//        (서버가 꺼져 과목이 없거나, 로그인 여부에 따라 없는 요소 등).
//   all: 선택자에 맞는 요소를 전부 찾는다 (union과 같이 쓰면 전부를 감싸는 하나의 영역)
//   visible: 'clip'이면 스크롤·카드에 잘린 부분은 빼고 보이는 부분만 비춘다
//   union: 찾은 요소들을 하나의 사각형으로 합쳐 비춘다
//   ctx: 이 단계에서 화면에 열어 둘 곳. 'detail'(학기 크게 보기) / 'ec'(나의 비교과). 단계가 바뀌면 튜토리얼이 알아서 열고 닫는다(고른 과목은 바뀌지 않는다)
//   need: 시작할 때 이 요소가 있어야 단계를 넣는다 (ctx 단계는 열기 전이라 sel로 찾을 수 없어서 따로 둔다)
//   side: 'r'이면 안내 박스를 항상 구멍 오른쪽에 둔다 (공간이 모자라면 오른쪽 패널 위에 겹친다)
//   press: 이 단계에서 사용자가 실제로 누르거나 마우스를 올릴 수 있는 곳의 선택자(배열 가능) (그 부분만 막이 뚫린다. 나머지는 막혀 있다). pressAll: 맞는 요소를 전부
//   undo: 누른 걸 단계를 벗어나거나 닫을 때 되돌리는 방법. 'course' = 튜토리얼 중 사용자가 바꾼 과목만 다시 토글 / 'tag' = 눌려 있는 딱지를 푼다 / 'unit' = 눌려 있는 직무역량 '○과목' 버튼을 푼다 / 'type' = 눌려 있는 비교과 유형 버튼을 푼다
//   glow: 누르라고 천천히 커졌다 작아지는 대상 종류 ('course' 첫 과목 / 'sem' 학기 이름 / 'unit' / 'tag' / 'type'). 모양은 tutorial.css
//   advanceOn: 이 선택자가 화면에 생기면 자동으로 다음 단계로 (예: 학기 카드를 누르면 학기 크게 보기가 열린다)
//   extra: { when, sel } 눌러서 바뀐 화면을 같이 보여 주는 덧붙임 구멍. when이 화면에 있는 동안만 sel에 맞는 요소들(전부)을 구멍에 더한다
//   title / text: 안내 박스 글. text는 문자열이거나 ({ guest }) => 문자열 (guest: 로그인하지 않은 상태)
// 학기 단계가 비출 학기: "지금 학기" 딱지가 붙은 카드(로그인). 없으면(로그인 전 등) 첫 학기
const CUR = '.semesters:has(.sem.now) .sem.now, .semesters:not(:has(.sem.now)) .sem:first-child'
const cur = (rest) => CUR.split(', ').map((q) => q + rest)
// 눌러서 강조된 로드맵 과목(.hit)이 어둡게 가려지지 않게, 강조가 켜져 있는 동안만 그 과목들을 구멍에 덧붙인다
const EXTRA_HIT = { when: '.semesters.focusing', sel: '.semesters li.hit' }

export const STEPS = [
  { sel: cur(' button.course'), press: cur(' button.course'), undo: 'course', glow: 'course', title: '과목', text: '과목을 눌러 내 로드맵에 담거나 뺄 수 있어요. 담은 만큼 졸업학점과 직무역량이 바뀌어요.' },
  { sel: [...cur(' > header'), ...cur(' li')], all: true, union: true, visible: 'clip', press: cur(' > header'), glow: 'sem', advanceOn: '.detail.settled', title: '학기 카드', text: '학기 이름을 누르면 그 학기 과목을 크게 보고, 설명을 확인할 수 있어요.' },
  { sel: ['.detail .d-head', '.detail .d-split'], union: true, ctx: 'detail', need: '.semesters .sem > header', side: 'r', title: '학기 크게 보기', text: "과목을 누르면 과목 설명과 그 과목으로 채울 수 있는 직무 역량을 확인할 수 있어요." },
  { sel: ['.unit-sec .unit-head', '.unit-sec .units'], union: true, press: '.unit-sec .cnt:not(:disabled)', pressAll: true, undo: 'unit', glow: 'unit', extra: EXTRA_HIT, title: '직무역량', text: "이 직업에 필요한 능력이에요. '○과목'을 누르면 그 능력을 채울 수 있는 과목이 보여요." },
  { sel: '.legend', press: '.legend .tg:not(:disabled)', pressAll: true, undo: 'tag', glow: 'tag', extra: EXTRA_HIT, title: '이수구분으로 과목 보기', text: '전필(전공필수), 전선(전공선택) 같은 구분을 누르면 해당 과목만 모아 볼 수 있어요.' },
  { sel: ['.ec-head', '.ec-col > header', '.ec-row', '.ec-hint', '.ec-empty'], all: true, union: true, visible: 'clip', side: 'r', ctx: 'ec', need: '.ec-col', title: '나의 비교과', text: '아래로 내려가면 이 직업에 필요한 능력별 비교과 프로그램을 확인할 수 있어요.' },
  { sel: '.ec-legend', ctx: 'ec', need: '.ec-col', press: '.ec-legend .ec-type:not(:disabled)', pressAll: true, undo: 'type', glow: 'type', extra: { when: '.ec-row.hit', sel: '.ec-row.hit' }, title: '유형으로 비교과 보기', text: '학습, 전공, 진로, 상담 같은 유형을 누르면 해당하는 비교과 프로그램이 보여요.' },
  { sel: '.ec-row', ctx: 'ec', need: '.ec-row', press: ['.ec-row', '.ec-tip'], extra: { when: '.ec-tip', sel: '.ec-tip' }, title: '프로그램 자세히', text: '프로그램에 마우스를 올리면 일정과 설명을 확인하고, 바로 신청하러 갈 수 있어요.' },
]
