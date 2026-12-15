// 직무 분야와 세부 직업. ncs·tracks는 백엔드 개발자만 실제 데이터이고 나머지는 데이터가 들어오면 채운다.
export const FIELDS = [
  {
    id: 'dev', name: '개발자', icon: '💻', color: '#bcc8f0', ink: '#1d2f7a', desc: '서비스와 소프트웨어를\n직접 만드는 직무',
    jobs: [
      { id: 'web', name: '웹 개발자', icon: '🌐', desc: '웹사이트와 웹 서비스를\n처음부터 끝까지 구현', tracks: ['웹공학'] },
      {
        id: 'backend', name: '백엔드 개발자', icon: '🗄️', desc: '서버, API, 데이터베이스 등\n보이지 않는 곳을 담당', tracks: ['모바일소프트웨어', '웹공학'],
        ncs: [
          { name: '서버프로그램 구현', need: 5, courses: ['서버프로그래밍', '웹서버프레임워크', '백엔드아키텍처', '마이크로서비스'] },
          { name: 'SQL 활용', need: 4, courses: ['데이터베이스', '데이터베이스실무', '서버프로그래밍'] },
          { name: '인터페이스 구현', need: 5, courses: ['네트워크프로그래밍', '컴퓨터네트워크', '분산시스템', '클라우드컴퓨팅'] },
          { name: '애플리케이션 테스트', need: 4, courses: ['소프트웨어공학', '웹캡스톤 1'] },
        ],
      },
      { id: 'frontend', name: '프론트엔드 개발자', icon: '🖥️', desc: '사용자가 보고 만지는\n화면과 인터랙션을 구현', tracks: ['웹공학'] },
      { id: 'embedded', name: '임베디드 개발자', icon: '🚗', desc: '자동차·가전 속 하드웨어에서\n도는 소프트웨어 개발', tracks: ['모바일소프트웨어'] },
      { id: 'mobile', name: '모바일 앱 개발자', icon: '📱', desc: '안드로이드·iOS 앱을\n설계하고 개발', tracks: ['모바일소프트웨어'] },
      { id: 'game', name: '게임 개발자', icon: '🎮', desc: '게임 로직, 그래픽,\n엔진을 개발', tracks: ['디지털콘텐츠·가상현실'] },
    ],
  },
  {
    id: 'eng', name: '엔지니어', icon: '🛠️', color: '#b9f0d9', ink: '#0f5a3f', desc: '시스템과 인프라를\n설계하고 안정적으로 운영',
    jobs: [
      { id: 'cloud', name: '클라우드 엔지니어', icon: '☁️', desc: 'AWS 등 클라우드\n인프라 설계와 운영', tracks: [] },
      { id: 'devops', name: 'DevOps 엔지니어', icon: '♾️', desc: '빌드·배포 자동화로\n개발과 운영을 연결', tracks: [] },
      { id: 'network', name: '네트워크 엔지니어', icon: '🔗', desc: '네트워크 장비와\n통신망 구축·관리', tracks: [] },
      { id: 'qa', name: 'QA 엔지니어', icon: '🐞', desc: '테스트로 버그를 찾고\n품질을 보증', tracks: [] },
    ],
  },
  {
    id: 'elec', name: '전기·전자', icon: '⚡', color: '#f5d5bb', ink: '#7a3d0f', desc: '전기 설비부터 회로,\n반도체까지',
    jobs: [
      { id: 'power', name: '전기기사', icon: '🔌', desc: '전력 설비의\n설계·시공·유지보수', tracks: [] },
      { id: 'circuit', name: '회로 설계', icon: '🔲', desc: '전자 회로와\nPCB를 설계', tracks: [] },
      { id: 'fab', name: '반도체 공정', icon: '💿', desc: '웨이퍼 위에 칩을 만드는\n공정 관리', tracks: [] },
      { id: 'control', name: '제어계측', icon: '📟', desc: '센서로 측정하고\n설비를 자동 제어', tracks: [] },
    ],
  },
  {
    id: 'data', name: '데이터·AI', icon: '📊', color: '#d9bff0', ink: '#4b1f7a', desc: '데이터로 문제를\n정의하고 해결',
    jobs: [
      { id: 'analyst', name: '데이터 분석가', icon: '📈', desc: '데이터에서 인사이트를 뽑아\n의사결정을 도움', tracks: ['빅데이터'] },
      { id: 'dataeng', name: '데이터 엔지니어', icon: '🗃️', desc: '데이터 파이프라인과\n저장소 구축', tracks: ['빅데이터'] },
      { id: 'ml', name: '머신러닝 엔지니어', icon: '🧠', desc: '모델을 학습시키고\n서비스에 배포', tracks: ['빅데이터'] },
      { id: 'airesearch', name: 'AI 연구원', icon: '🤖', desc: '새로운 AI 모델과\n알고리즘 연구', tracks: ['빅데이터'] },
    ],
  },
  {
    id: 'sec', name: '보안', icon: '🛡️', color: '#f0b9c8', ink: '#7a1f3a', desc: '시스템과 데이터를\n위협으로부터 보호',
    jobs: [
      { id: 'seceng', name: '보안 엔지니어', icon: '🔐', desc: '시스템과 네트워크의\n보안 체계 구축', tracks: [] },
      { id: 'respond', name: '침해사고 대응', icon: '🚨', desc: '보안 사고를\n분석하고 대응', tracks: [] },
      { id: 'consult', name: '보안 컨설턴트', icon: '📋', desc: '취약점을 점검하고\n개선 방안 제시', tracks: [] },
    ],
  },
  {
    id: 'design', name: '기획·디자인', icon: '🎨', color: '#b9e6f0', ink: '#0f4f66', desc: '서비스를 설계하고\n경험을 디자인',
    jobs: [
      { id: 'pm', name: '서비스 기획자', icon: '🧭', desc: '서비스의 목표와\n기능을 정의', tracks: [] },
      { id: 'uxui', name: 'UX/UI 디자이너', icon: '✏️', desc: '사용자 경험과\n화면을 디자인', tracks: [] },
      { id: 'product', name: '프로덕트 매니저', icon: '📐', desc: '제품의 방향과\n우선순위를 관리', tracks: [] },
    ],
  },
]

export function findJob(jobId) {
  for (const field of FIELDS) {
    const job = field.jobs.find((j) => j.id === jobId)
    if (job) return { job, field }
  }
  return null
}
