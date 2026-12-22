// 가나다순: 한글로 시작하는 이름이 먼저, 그다음 영어, 나머지(숫자 등)는 맨 뒤
const group = (n) => (/^[가-힣]/.test(n) ? 0 : /^[A-Za-z]/.test(n) ? 1 : 2)

export const byName = (a, b) => group(a.name) - group(b.name) || a.name.localeCompare(b.name, 'ko')
