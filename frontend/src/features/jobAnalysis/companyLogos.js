// 기업명 → 로고 이미지 주소. 이미지는 DB가 아니라 logos/ 폴더에 두고, 서버가 준 기업 이름과 파일 이름을 맞춰 찾는다
// - 로고 추가: logos/ 에 '기업명.svg'(png·jpg·webp도 됨)를 넣기만 하면 된다. 코드 수정 없음
// - 띄어쓰기·대소문자·괄호 안 글자는 무시한다: '토스(비바리퍼블리카)' → 토스.png, 'LG CNS' → lgcns.png
const files = import.meta.glob('./logos/*.{svg,png,jpg,jpeg,webp}', { eager: true, query: '?url', import: 'default' })

// NFC: 맥에서 만든 한글 파일 이름은 자모가 풀려 있어 합쳐서 비교한다
const keyOf = (name) => name.normalize('NFC').replace(/\(.*?\)/g, '').replace(/\s+/g, '').toLowerCase()

const LOGOS = new Map(Object.entries(files).map(([path, url]) => [keyOf(path.split('/').pop().replace(/\.[^.]+$/, '')), url]))

// 파일이 없는 기업은 null (CompanyLogo가 첫 글자로 대신 그린다)
export const logoOf = (name = '') => LOGOS.get(keyOf(name)) ?? null
