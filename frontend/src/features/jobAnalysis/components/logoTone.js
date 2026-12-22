// 기업 로고 배지 색: 이름으로 정해지는 상상로드 팔레트 색 (같은 기업은 늘 같은 색)
const TONES = ['#0f5be8', '#0f9b8e', '#6b4fe8', '#d23f8c', '#0a3a99', '#0aa5c9']

export function logoTone(name = '') {
  let h = 0
  for (const ch of name) h = (h * 31 + ch.codePointAt(0)) >>> 0
  return TONES[h % TONES.length]
}
