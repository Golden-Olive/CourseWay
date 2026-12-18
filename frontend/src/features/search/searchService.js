// 검색(길부기에게 묻기) 데모: 정해진 질문에만 정해진 답을 돌려준다. 데이터는 mocks/searchAnswers.json
import data from '../../mocks/searchAnswers.json'

const norm = (s) => s.replace(/[\s.,!?~'"]/g, '').toLowerCase()

export function findAnswer(question) {
  const q = norm(question)
  const hit = data.answers.find((a) => norm(a.question) === q || a.keywords.every((k) => q.includes(norm(k))))
  return hit ?? data.fallback
}

export const SAMPLE_RECENT = data.recent
