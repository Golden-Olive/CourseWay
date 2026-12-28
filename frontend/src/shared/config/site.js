// 푸터와 사용법 화면에서 쓰는 사이트 정보. 이름이나 링크, 문의 메일은 여기서만 바꾸면 된다.
export const SITE = {
  name: '한성길부기', // 사이트 이름: 헤더 메뉴와 푸터 글자가 이 값을 따라간다
  feature: '상상로드', // 로드맵 기능 이름 (헤더 메뉴)
  career: '진로로드맵', // 상상로드와 별개인 새 로드맵 화면 이름 (헤더 메뉴)
  caption: '한성대학교 HSU e-advisor 진로로드맵 공모전 · 팀 황금올리브',
  contactEmail: 'contact@example.com', // TODO: 실제 문의 메일로 바꾸기
}

// 헤더를 숨길 화면. 로그인 전용 홈으로 바꿀 때 'start'를 넣으면 홈에서만 헤더가 사라진다
//   화면 이름: 'start' | 'roadmap' | 'careerMake' | 'careerList' | 'guide' | 'search' | 'jobAnalysis'
export const HEADER_HIDDEN_PAGES = []

export const LINKS = [
  { label: '한성대학교', href: 'https://www.hansung.ac.kr' },
  { label: '종합정보시스템', href: 'https://info.hansung.ac.kr' },
  { label: 'e-Class', href: 'https://learn.hansung.ac.kr' },
]
