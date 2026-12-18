// 검색(길부기에게 묻기) 데모: 정해진 질문에만 정해진 답을 돌려준다. 데이터는 mocks/searchAnswers.json
import data from '../../mocks/searchAnswers.json'

const norm = (s) => s.replace(/[\s.,!?~'"]/g, '').toLowerCase()

export function findAnswer(question) {
  const q = norm(question)
  const hit = data.answers.find((a) => norm(a.question) === q || a.keywords.every((k) => q.includes(norm(k))))
  return hit ?? data.fallback
}

// 대화 하나 = { id, group, title, messages: [{ question, answer }] }. 제목은 첫 질문이고, 목록에서는 길면 ... 으로 줄인다
export function newConversation(question) {
  return { id: `c${Date.now()}`, group: '오늘', title: question, messages: [] }
}

// 샘플 대화: 답변은 질문으로 다시 찾아서 채운다
export const SAMPLE_CONVERSATIONS = data.conversations.map((c) => ({
  ...c,
  title: c.messages[0].question,
  messages: c.messages.map((m) => ({ question: m.question, answer: findAnswer(m.question) })),
}))
