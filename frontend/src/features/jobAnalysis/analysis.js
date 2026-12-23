// 직무분석 계산 (순수 함수). 3D 도시, 역량 목록, 지표, 레이더가 모두 같은 결과를 쓴다.

export const STRONG_LEVEL = 60 // 이 이상이면 '달성'으로 센다
export const GOOD_FULFILLMENT = 80 // 종합 충족률 막대가 초록이 되는 기준

// 기업 하나와 내 역량 비교
// - items: 요구 역량별 { id, name, common, mine, required, gap(내 - 요구, %p), met }
// - fulfillment: Σ min(나, 요구) ÷ Σ 요구 × 100
// - avgShortGap: 부족한 역량들의 평균 격차(음수, 부족이 없으면 0)
// - biggestGap: 가장 많이 부족한 역량 (부족이 없으면 null)
export function compareCompany(model, company) {
  const items = company.requirements.map(({ id, required }) => {
    const s = model.skills[id]
    const gap = s.level - required
    return { id, name: s.name, common: s.common, mine: s.level, required, gap, met: gap >= 0 }
  })
  const reqSum = items.reduce((a, i) => a + i.required, 0)
  const hitSum = items.reduce((a, i) => a + Math.min(i.mine, i.required), 0)
  const shorts = items.filter((i) => !i.met)
  return {
    items,
    total: items.length,
    metCount: items.length - shorts.length,
    fulfillment: reqSum ? Math.round((hitSum / reqSum) * 100) : 100,
    avgShortGap: shorts.length ? Math.round(shorts.reduce((a, i) => a + i.gap, 0) / shorts.length) : 0,
    biggestGap: shorts.reduce((worst, i) => (!worst || i.gap < worst.gap ? i : worst), null),
  }
}

// 기업을 고르기 전 요약: 평균 역량, 기준 이상 개수, 가장 낮은 역량
export function summarize(model) {
  const list = model.competencies
  const avg = list.length ? Math.round(list.reduce((a, c) => a + c.level, 0) / list.length) : 0
  const weakest = list.reduce((w, c) => (!w || c.level < w.level ? c : w), null)
  return { avg, strongCount: list.filter((c) => c.level >= STRONG_LEVEL).length, total: list.length, weakest }
}

// 추천 기업 목록: 충족률을 붙이고 정렬 (order: 'desc' | 'asc')
// order: 'desc' 충족률 높은 순 / 'asc' 낮은 순 / 'name' 가나다 순
const PICK_COUNT = 2

export function rankCompanies(model, order = 'desc') {
  const dir = order === 'asc' ? 1 : -1
  const byName = (a, b) => a.company.name.localeCompare(b.company.name, 'ko')
  const scored = model.companies.map((c) => ({ company: c, fulfillment: compareCompany(model, c).fulfillment }))
  // 부기픽: 정렬과 상관없이 충족률 상위 PICK_COUNT개. 화면에 보이는 퍼센트(반올림)가 마지막 순위와 같으면 같이 붙인다
  const sortedDesc = [...scored].sort((a, b) => b.fulfillment - a.fulfillment || byName(a, b))
  const cutoff = sortedDesc[Math.min(PICK_COUNT, sortedDesc.length) - 1]?.fulfillment
  const top = new Set(sortedDesc.filter((r) => r.fulfillment >= cutoff).map((r) => r.company.id))
  return scored
    .map((r) => ({ ...r, pick: top.has(r.company.id) }))
    .sort((a, b) => (order === 'name' ? byName(a, b) : dir * (a.fulfillment - b.fulfillment) || byName(a, b)))
}

// 요구 자격증 + 내가 가졌는지
export function certificateStatus(model, company) {
  return company.certificates.map((name) => ({ name, owned: model.ownedCertificates.has(name) }))
}

// 3D 건물 상태: 기업을 고르면 요구 역량은 met/short, 나머지는 idle. 고르지 않으면 모두 base
export function buildingStates(model, comparison) {
  const byId = Object.fromEntries((comparison?.items ?? []).map((i) => [i.id, i]))
  return Object.fromEntries(
    model.competencies.map((c) => {
      const item = byId[c.id]
      if (!comparison) return [c.id, { state: 'base', required: null }]
      if (!item) return [c.id, { state: 'idle', required: null }]
      return [c.id, { state: item.met ? 'met' : 'short', required: item.required }]
    }),
  )
}

// 받침 있는 글자면 이/은, 없으면 가/는
export function josa(word, withBatchim, withoutBatchim) {
  const code = word.charCodeAt(word.length - 1) - 0xac00
  if (code < 0 || code > 11171) return withoutBatchim
  return code % 28 ? withBatchim : withoutBatchim
}
