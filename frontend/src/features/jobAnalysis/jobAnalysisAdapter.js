// 서버(또는 예시) JSON → 화면 모델
// 화면 모델
//   skills:      { [id]: { id, name, level, common, grid? } }  직무 역량 + 공통 역량을 한 곳에서 찾도록 합친 표
//   competencies: 직무 역량(3D 건물) 목록, 높은 순
//   companies:   [{ id, name, initial, role, description, pick, certificates, advice, requirements: [{ id, required }] }]
//   ownedCertificates: Set<string>
const clampPercent = (v) => Math.max(0, Math.min(100, Math.round(Number(v) || 0)))

export function toAnalysisModel(raw) {
  const competencies = (raw.competencies ?? [])
    .map((c, i) => ({
      id: String(c.id),
      name: c.name,
      level: clampPercent(c.level),
      common: false,
      // 3×3 격자 위치가 없으면 들어온 순서대로 채운다
      grid: Array.isArray(c.grid) ? c.grid : [Math.floor(i / 3), i % 3],
    }))
    .sort((a, b) => b.level - a.level)

  const commons = (raw.common_competencies ?? []).map((c) => ({ id: String(c.id), name: c.name, level: clampPercent(c.level), common: true }))

  const skills = Object.fromEntries([...competencies, ...commons].map((s) => [s.id, s]))

  const companies = (raw.companies ?? []).map((c) => ({
    id: String(c.id),
    name: c.name,
    initial: c.initial ?? c.name.slice(0, 1),
    role: c.role ?? '',
    description: c.description ?? '',
    pick: Boolean(c.pick),
    certificates: c.certificates ?? [],
    advice: c.advice ?? '',
    // 모르는 역량 id는 빼고 받는다
    requirements: (c.requirements ?? []).filter((r) => skills[r.id]).map((r) => ({ id: String(r.id), required: clampPercent(r.required) })),
  }))

  return { skills, competencies, companies, ownedCertificates: new Set(raw.owned_certificates ?? []) }
}
