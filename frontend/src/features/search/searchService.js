// 검색(길부기에게 묻기)
// - askSearch: 서버(POST /search)에 묻고 화면용 답으로 바꾼다
// - 서버에 연결할 수 없으면 데모 질문(mocks/searchAnswers.json)에 한해 정해진 답을 보여 준다
import data from '../../mocks/searchAnswers.json'
import { errorAnswer, fromMock, toAnswer } from './searchAdapter.js'
import { postSearch } from './searchApi.js'

const norm = (s) => s.replace(/[\s.,!?~'"]/g, '').toLowerCase()

// 데모 질문이면 그 답, 아니면 null
function findDemoAnswer(question) {
  const q = norm(question)
  return data.answers.find((a) => norm(a.question) === q || a.keywords.every((k) => q.includes(norm(k)))) ?? null
}

// 질문 + 이전 답의 context → 화면용 답 (항상 답을 돌려주고 예외를 던지지 않음)
export async function askSearch(question, context) {
  try {
    return toAnswer(await postSearch(question, context))
  } catch (e) {
    console.warn('[검색] 서버 호출 실패:', e.message)
    if (e.status === 0) {
      const demo = findDemoAnswer(question)
      if (demo) return fromMock(demo)
      return errorAnswer('검색 서버에 연결할 수 없어요. backend 폴더에서 서버를 켰는지 확인해 주세요.')
    }
    return errorAnswer(`답을 찾는 중에 문제가 생겼어요. (${e.message})`)
  }
}

// 대화 하나 = { id, group, title, context, messages: [{ question, answer }] }
// - 제목은 첫 질문이고, 목록에서는 길면 ... 으로 줄인다
// - context: 서버가 준 이어 묻기 값 (대화마다 따로)
export function newConversation(question) {
  return { id: `c${Date.now()}`, group: '오늘', title: question, context: null, messages: [] }
}

// 추천 질문 (mocks/searchAnswers.json conversations): 시작 화면과 왼쪽 목록의 '추천 질문'에 보인다
// - suggested: 누르면 저장된 답을 여는 대신 새 대화로 서버에 바로 묻는다 (SearchPage.openConversation)
export const SAMPLE_CONVERSATIONS = data.conversations.map((c) => ({
  ...c,
  title: c.messages[0].question,
  context: null,
  messages: c.messages.map((m) => {
    const demo = findDemoAnswer(m.question)
    return { question: m.question, answer: demo ? fromMock(demo) : null }
  }),
}))
