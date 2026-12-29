import { useEffect, useRef, useState } from 'react'
import { askSearch, newConversation, SUGGESTIONS } from '../features/search/searchService.js'
import { navView, onNav, pushNav } from '../app/navHistory.js'
import { Dots, SearchCards } from '../features/search/components/SearchCards.jsx'

// 검색: 질문 전에는 가운데 입력창(시작 화면), 질문하면 대화 화면으로 바뀐다
function Composer({ placeholder, onSend, autoFocus }) {
  const [text, setText] = useState('')
  const send = () => {
    if (!text.trim()) return
    onSend(text.trim())
    setText('')
  }
  return (
    <form className="composer" onSubmit={(e) => (e.preventDefault(), send())}>
      <textarea
        rows={1}
        value={text}
        autoFocus={autoFocus}
        placeholder={placeholder}
        aria-label="질문 입력"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            send()
          }
        }}
      />
      <button className="send" type="submit" aria-label="보내기" disabled={!text.trim()}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6" /></svg>
      </button>
    </form>
  )
}

function Chips({ label, questions, onAsk }) {
  return (
    <div className="s-chips">
      {label && <span>{label}</span>}
      {questions.map((q) => (
        <button key={q} type="button" onClick={() => onAsk(q)}>{q}</button>
      ))}
    </div>
  )
}

function Answer({ a, onAsk, onRoadmap, onBuilt }) {
  return (
    <div className="s-a">
      <p>{a.text.map((s, i) => (s.em ? <b key={i}>{s.t}</b> : <span key={i}>{s.t}</span>))}</p>
      <SearchCards cards={a.cards} onRoadmap={onRoadmap} onBuilt={onBuilt} />
      {a.followUps?.length > 0 && <Chips label="이어서 질문하기" questions={a.followUps} onAsk={onAsk} />}
    </div>
  )
}

// 새 질문은 새 대화가 되고, 대화 화면에서 물으면 그 대화에 이어진다. 처음부터 다시 물으려면 헤더의 '검색'을 누른다
export default function SearchPage({ user, seed, conversations, setConversations, onRoadmap }) {
  // 뒤로·앞으로 온 경우에는 그때 보던 대화를 그대로 다시 연다 (마지막 질문까지 내려간 채로)
  const [activeId, setActiveId] = useState(() => navView().chat ?? null) // null: 시작 화면
  const endRef = useRef(null)

  const active = conversations.find((c) => c.id === activeId)
  const messages = active?.messages ?? []

  // 대화 하나의 메시지 하나를 바꾼다
  function updateMessage(convId, index, change, context) {
    setConversations((list) =>
      list.map((c) =>
        c.id !== convId
          ? c
          : { ...c, context: context ?? c.context, messages: c.messages.map((m, i) => (i === index ? { ...m, ...change } : m)) },
      ),
    )
  }

  // 서버(POST /search)에 물어 답 하나를 채운다. 기다리는 동안에는 loading으로 "답을 찾는 중"을 보여 준다
  // - 대화마다 서버 context(이어 묻기 값, 예: "3학년은요?"의 직업)를 따로 저장한다
  // - 물을 때의 context를 메시지에 남겨 둔다 (로드맵을 다 만든 뒤 같은 질문을 다시 물을 때 씀)
  async function fill(convId, index, q, context) {
    updateMessage(convId, index, { loading: true, asked: context })
    const answer = await askSearch(q, context)
    updateMessage(convId, index, { answer, loading: false }, answer.context)
  }

  // 만드는 중 카드가 로드맵을 다 만들면 같은 질문을 다시 물어 저장된 로드맵 답으로 바꾼다 → 바꿨으면 true
  // - 다시 받은 답이 오류이거나 또 만드는 중이면 바꾸지 않는다 (카드가 "만들었어요"로 바뀜)
  // - 대화의 이어 묻기 값(context)은 마지막 질문일 때만 새 답의 값으로 바꾼다
  async function refresh(convId, index) {
    const conv = conversations.find((c) => c.id === convId)
    const m = conv?.messages[index]
    if (!m) return false
    const answer = await askSearch(m.question, m.asked ?? null)
    if (answer.route === 'error' || answer.cards.some((c) => c.kind === 'building')) return false
    updateMessage(convId, index, { answer }, index === conv.messages.length - 1 ? answer.context : undefined)
    return true
  }

  // 질문을 대화에 붙이고(대화가 없으면 새로 만든다), 서버 답이 오면 채운다
  // 앞 답을 기다리는 동안에는 같은 대화에 새 질문을 받지 않는다 (이어 묻기 context가 꼬이지 않게)
  function ask(q) {
    if (messages.some((m) => m.loading)) return
    const conv = active ?? newConversation()
    const index = conv.messages.length
    setConversations((list) => [
      { ...conv, messages: [...conv.messages, { question: q, answer: null, loading: true, asked: conv.context ?? null }] },
      ...list.filter((c) => c.id !== conv.id),
    ])
    if (conv.id !== activeId) pushNav({ chat: conv.id }) // 새 대화는 기록 한 칸
    setActiveId(conv.id)
    fill(conv.id, index, q, conv.context ?? null)
  }

  // 브라우저 뒤로·앞으로: 기록에 적힌 대화를 연다
  useEffect(() => onNav((view) => setActiveId(view.chat ?? null)), [])

  // 홈 검색창에서 넘어온 질문은 새 대화로 바로 보낸다 (개발 모드에서 effect가 두 번 돌아도 한 번만)
  const seeded = useRef(false)
  useEffect(() => {
    if (seed && !seeded.current) {
      seeded.current = true
      ask(seed)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages.length, messages[messages.length - 1]?.answer])

  if (!active) {
    return (
      <main className="search">
        <section className="s-start">
          <img src="/bugi-closed.png" alt="" />
          <h2>
            {user ? `${user.name} 님, ` : ''}<em>무엇이든</em> 물어보세요
          </h2>
          <Composer autoFocus placeholder="과목, 트랙, 직업, 졸업 학점을 물어보세요" onSend={ask} />
          <Chips questions={SUGGESTIONS} onAsk={ask} />
        </section>
      </main>
    )
  }
  return (
    <main className="search">
      <div className="s-thread" key={active.id}>
        {messages.map((m, i) => (
          <div className="s-turn" key={i}>
            <div className="s-q">{m.question}</div>
            {m.answer ? (
              <Answer a={m.answer} onAsk={ask} onRoadmap={onRoadmap} onBuilt={() => refresh(active.id, i)} />
            ) : (
              <div className="s-wait" role="status">
                <Dots />
                답을 찾고 있어요
              </div>
            )}
          </div>
        ))}
        <div ref={endRef} />
      </div>
      <div className="s-dock">
        <Composer key={active.id} placeholder="자유롭게 질문하기" onSend={ask} autoFocus />
      </div>
    </main>
  )
}
