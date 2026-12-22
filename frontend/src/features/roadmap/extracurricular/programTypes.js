// 비교과 프로그램 유형 → 말풍선·범례에 쓰는 짧은 딱지. (프로그램 줄에는 딱지를 달지 않는다)
export const PROGRAM_TYPES = [
  { type: '학습역량강화', tag: '학습', key: 'study' },
  { type: '전공역량강화', tag: '전공', key: 'major' },
  { type: '진로·취업지원', tag: '진로', key: 'career' },
  { type: '상담·심리지원', tag: '상담', key: 'counsel' },
]
const BY_TYPE = new Map(PROGRAM_TYPES.map((t) => [t.type, t]))
// 모르는 유형이면 유형 이름 앞 두 글자를 딱지로 쓴다
export const typeInfo = (type) => BY_TYPE.get(type) ?? { type, tag: String(type ?? '').slice(0, 2), key: 'etc' }
