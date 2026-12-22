// 상상로드 튜토리얼 단계 데이터. 단계를 추가·수정·삭제하려면 이 배열만 고치면 된다. 순서는 바깥 요소 → 안쪽 요소.
//   sel: 비출 요소의 CSS 선택자. 배열이면 찾은 요소들을 모두 감싸는 영역을 비춘다. 화면에서 못 찾으면 그 단계는 건너뛴다
//        (서버가 꺼져 과목이 없거나, 로그인 여부에 따라 없는 요소 등).
//   all: 선택자에 맞는 요소를 전부 찾는다 (union과 같이 쓰면 전부를 감싸는 하나의 영역)
//   union: 찾은 요소들을 하나의 사각형으로 합쳐 비춘다
//   ctx: 이 단계에서 화면에 열어 둘 곳. 'detail'(학기 크게 보기) / 'ec'(나의 비교과). 단계가 바뀌면 튜토리얼이 알아서 열고 닫는다(고른 과목은 바뀌지 않는다)
//   need: 시작할 때 이 요소가 있어야 단계를 넣는다 (ctx 단계는 열기 전이라 sel로 찾을 수 없어서 따로 둔다)
//   title / text: 상상부기 말풍선. text는 문자열이거나 ({ guest }) => 문자열 (guest: 로그인하지 않은 상태)
export const STEPS = [
  { sel: '.header', title: '위쪽 메뉴', text: ({ guest }) => `검색, 상상로드, 직무분석, 사용법 화면으로 오갈 수 있어요. ${guest ? '오른쪽 로그인 버튼으로 로그인하면 내 수강 기록이 반영돼요.' : '오른쪽에는 내 정보와 로그아웃이 있어요.'}` },
  { sel: ['.rm-hellorow', '.semesters .sem > header', '.semesters .sem li'], all: true, union: true, title: '4년의 로드맵', text: '1학년 1학기부터 4학년 2학기까지, 학기마다 들으면 좋을 과목이 모여 있어요.' },
  { sel: ['.job-sec', '.credit-sec', '.unit-sec', '.legend'], union: true, title: '오른쪽 패널', text: '직업, 트랙, 학점, 직무역량이 모여 있어요. 학점과 직무역량은 과목을 고르면 바뀌어요.' },
  { sel: ['.roadbar', '.roadbar .road-bugi'], union: true, title: '아래 길', text: ({ guest }) => (guest ? '길 위의 부기가 출발선에서 시작해요. 학기를 크게 보면 부기가 그 학기까지 걸어가요.' : '길 위의 부기가 지금 내가 있는 학기를 알려 줘요. 학기를 크게 보면 부기가 그 학기까지 걸어가요.') },
  { sel: ['.semesters .sem:first-child > header', '.semesters .sem:first-child li'], all: true, union: true, title: '학기 카드', text: '학기 이름을 누르면 크게 열려서 과목 설명과 관련 직무를 볼 수 있어요.' },
  { sel: ['.semesters .sem.now > header', '.semesters .sem.now li'], all: true, union: true, title: '지금 학기', text: "'지금 학기'가 붙은 학기예요. 이수 완료한 학기는 고정되고, 이 학기부터 고를 수 있어요." },
  { sel: 'button.course', title: '과목', text: '과목을 누르면 내 로드맵에 담기고, 다시 누르면 빠져요.' },
  { sel: '.detail', ctx: 'detail', need: '.semesters .sem > header', title: '학기 크게 보기', text: '학기 이름을 누르면 이렇게 크게 열려요. 왼쪽 목록에서 과목을 누르면 오른쪽에 설명이 나오고, 위쪽 학기 버튼으로 다른 학기로 바로 넘어갈 수 있어요.' },
  { sel: '.detail .ds-view', ctx: 'detail', need: '.semesters .sem > header', title: '과목 설명과 직무', text: '과목 설명과 이 과목이 채우는 직무 역량을 볼 수 있어요. 담기 버튼으로 바로 내 로드맵에 넣을 수도 있어요.' },
  { sel: '.d-back', ctx: 'detail', need: '.semesters .sem > header', title: '돌아가기', text: '전체 학기 보기를 누르면 처음 화면으로 돌아와요. 다음 단계로 넘어가면 자동으로 닫혀요.' },
  { sel: ['.sel-all', '.save-img'], title: '한 번에 고르고, 저장하기', text: '과목을 한 번에 고르거나 풀 수 있어요. 다 짰으면 PDF로 저장해 두세요.' },
  { sel: '.job-sec', title: '선택한 직업', text: '지금 보는 직업이에요. 위쪽 메뉴의 상상로드를 누르면 다른 직업으로 바꿀 수 있어요.' },
  { sel: ['section:has(> .tracks) > h3', '.tracks', '.my-tracks'], union: true, title: '추천 트랙', text: '이 로드맵을 만든 트랙이에요. 로그인하면 내 트랙도 함께 보여요.' },
  { sel: '.credit-sec', title: '취득학점과 비교과 점수', text: ({ guest }) => `과목을 고르면 졸업에 필요한 130학점 중 얼마나 골랐는지 올라가고, 비교과 점수도 함께 보여요. ${guest ? '로그인하면 이수한 학점과 비교과가 반영돼요.' : ''}` },
  { sel: ['.unit-sec .unit-head', '.unit-sec .units'], union: true, title: '직무역량 · NCS', text: "직업에 필요한 능력이에요. 오른쪽 '○과목'을 누르면 그 능력을 채우는 과목이 강조돼요." },
  { sel: '.legend', title: '이수구분 보는 법', text: '제목을 누르면 이수구분 딱지 설명이 펼쳐져요. 딱지를 누르면 그 구분의 과목이 강조돼요.' },
  { sel: '.ec', ctx: 'ec', need: '.ec-col', title: '나의 비교과', text: '아래로 내려가면 도움이 되는 비교과 프로그램이 능력별로 나와요.' },
  { sel: '.ec-col', ctx: 'ec', need: '.ec-col', title: '능력별 프로그램', text: '능력마다 채울 수 있는 프로그램이 모여 있어요.' },
  { sel: '.ec-row', ctx: 'ec', need: '.ec-row', title: '프로그램 자세히', text: '프로그램에 마우스를 올리면 일정과 설명이 나와요.' },
]
