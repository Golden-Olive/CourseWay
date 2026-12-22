import { useEffect, useRef, useState } from 'react'
import { askSearch, newConversation } from '../features/search/searchService.js'
import { navView, onNav, pushNav } from '../app/navHistory.js'
import { SearchCards } from '../features/search/components/SearchCards.jsx'

// 검색: 질문 전에는 가운데 입력창(시작 화면), 질문하면 대화 화면으로 바뀐다
const PanelIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="3" /><path d="M9.5 4.5v15" /></svg>
)
const BulbIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 18h6M10 21h4" /><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z" /></svg>
)
const SendIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6" /></svg>
)
const NewIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4.5H7a2.5 2.5 0 0 0-2.5 2.5v10A2.5 2.5 0 0 0 7 19.5h10a2.5 2.5 0 0 0 2.5-2.5v-5" /><path d="M17.5 3.5l3 3-7 7H10.5v-3z" /></svg>
)

function Composer({ big, placeholder, onSend, autoFocus }) {
  const [text, setText] = useState('')
  const send = () => {
    if (!text.trim()) return
    onSend(text.trim())
    setText('')
  }
  return (
    <form className={big ? 'composer big' : 'composer'} onSubmit={(e) => (e.preventDefault(), send())}>
      <textarea
        rows={big ? 3 : 1}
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
        <SendIcon />
      </button>
    </form>
  )
}

function Answer({ a, onAsk, onRoadmap, onBuilt }) {
  return (
    <div className="ans">
      <div className="ans-av" role="img" aria-label="길부기" />
      <div className="ans-col">
        <div className="ans-bubble">
          <p>
            {a.text.map((s, i) => (s.em ? <b key={i}>{s.t}</b> : <span key={i}>{s.t}</span>))}
          </p>
          <SearchCards cards={a.cards} onRoadmap={onRoadmap} onBuilt={onBuilt} />
        </div>
        {a.followUps?.length > 0 && (
          <div className="follow">
            이어서 물어보기
            {a.followUps.map((f) => (
              <button key={f} onClick={() => onAsk(f)}>{f}</button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// 최근 기록은 대화 단위다. 목록의 대화를 누르면 새로 묻지 않고 그 대화를 그대로 다시 열고, 거기서 이어서 물을 수 있다
export default function SearchPage({ user, seed, conversations, setConversations, onRoadmap }) {
  // 뒤로·앞으로 온 경우에는 그때 보던 대화를 그대로 다시 연다 (마지막 질문까지 내려간 채로)
  const [activeId, setActiveId] = useState(() => navView().chat ?? null) // null: 시작 화면
  const [open, setOpen] = useState(() => !!navView().chat)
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

  // 질문을 대화에 붙이고(대화가 없으면 새로 만든다), 서버 답이 오면 채운다. 이어서 물은 대화는 목록 맨 위로 올린다
  // 앞 답을 기다리는 동안에는 같은 대화에 새 질문을 받지 않는다 (이어 묻기 context가 꼬이지 않게)
  // fresh: 지금 대화에 붙이지 않고 새 대화로 묻는다 (추천 질문)
  function ask(q, fresh = false) {
    const cur = fresh ? null : active
    if (cur?.messages.some((m) => m.loading)) return
    const conv = cur ?? newConversation(q)
    const index = conv.messages.length
    setConversations((list) => [
      { ...conv, group: '오늘', messages: [...conv.messages, { question: q, answer: null, loading: true, asked: conv.context ?? null }] },
      ...list.filter((c) => c.id !== conv.id),
    ])
    if (conv.id !== activeId) pushNav({ chat: conv.id }) // 새 대화는 기록 한 칸
    setActiveId(conv.id)
    setOpen(true)
    fill(conv.id, index, q, conv.context ?? null)
  }

  // 대화를 다시 연다: 기록만 보여 주고 서버에 새로 묻지 않는다 (이어서 물으려면 아래 입력창 사용)
  // 추천 질문은 열 기록이 없으므로 새 대화로 바로 묻는다
  function openConversation(id) {
    if (id !== activeId) pushNav({ chat: id })
    const picked = conversations.find((c) => c.id === id)
    if (picked?.suggested) return ask(picked.title, true)
    setActiveId(id)
    setOpen(true)
  }

  // 답이 저장되지 않은 질문(샘플 대화)을 사용자가 눌렀을 때만 다시 묻는다
  function retry(index) {
    if (!active || active.messages.some((m) => m.loading)) return
    fill(active.id, index, active.messages[index].question, active.context ?? null)
  }

  function startNew() {
    pushNav({ chat: null })
    setActiveId(null)
  }

  // 브라우저 뒤로·앞으로: 기록에 적힌 대화를 연다
  useEffect(
    () =>
      onNav((view) => {
        setActiveId(view.chat ?? null)
        if (view.chat) setOpen(true)
      }),
    [],
  )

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

  const groups = conversations.reduce((acc, c) => {
    ;(acc[c.group] ??= []).push(c)
    return acc
  }, {})

  return (
    <main className={open ? 'search side-open' : 'search'}>
      {open ? (
        <aside className="s-side" aria-label="최근 대화">
          <div className="s-side-top">
            <b>최근 질문</b>
            <div className="s-side-btns">
              <button className="s-ib" onClick={startNew} aria-label="새 대화" title="새 대화"><NewIcon /></button>
              <button className="s-ib" onClick={() => setOpen(false)} aria-label="사이드바 닫기" title="사이드바 닫기"><PanelIcon /></button>
            </div>
          </div>
          {Object.entries(groups).map(([g, list]) => (
            <div key={g}>
              <h4>{g}</h4>
              <ul>
                {list.map((c) => (
                  <li key={c.id}>
                    <button className={c.id === activeId ? 'on' : ''} onClick={() => openConversation(c.id)} title={c.title}>{c.title}</button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </aside>
      ) : (
        <aside className="s-rail">
          <button className="s-ib" onClick={() => setOpen(true)} aria-label="사이드바 열기" title="사이드바 열기"><PanelIcon /></button>
        </aside>
      )}
      {active ? (
        <section className="s-chat" key={active.id}>
          <div className="s-thread">
            {messages.map((m, i) => (
              <div className="s-turn" key={i}>
                <div className="q"><div>{m.question}</div></div>
                {m.loading ? (
                  <div className="ans">
                    <div className="ans-av" aria-hidden="true" />
                    <div className="ans-bubble typing" aria-label="답변을 찾는 중"><i /><i /><i /></div>
                  </div>
                ) : m.answer ? (
                  <Answer a={m.answer} onAsk={ask} onRoadmap={onRoadmap} onBuilt={() => refresh(active.id, i)} />
                ) : (
                  <div className="ans">
                    <div className="ans-av" aria-hidden="true" />
                    <div className="ans-bubble s-empty">
                      <p>저장된 답이 없어요.</p>
                      <button onClick={() => retry(i)}>이 질문 다시 묻기</button>
                    </div>
                  </div>
                )}
              </div>
            ))}
            <div ref={endRef} />
          </div>
          <div className="s-dock">
            <Composer placeholder="계속 질문하기" onSend={ask} autoFocus />
          </div>
        </section>
      ) : (
        <section className="s-start">
          <img className="s-bugi" src="/bugi-closed.png" alt="" />
          <h2>
            {user ? `${user.name} 님, ` : ''}<em>무엇이든</em> 물어보세요
          </h2>
          <p>과목, 트랙, 직업, 졸업 학점까지 길부기가 찾아 드릴게요</p>
          <Composer big autoFocus placeholder="예) 웹 개발자가 되고 싶은데, 2학년 때 어떤 과목을 들으면 좋을까?" onSend={ask} />
          {/* 추천 질문 (mocks/searchAnswers.json): 누르면 새 대화로 바로 묻는다 */}
          {conversations.some((c) => c.suggested) && (
            <div className="s-recent" aria-label="추천 질문">
              <BulbIcon />
              {conversations.filter((c) => c.suggested).slice(0, 3).map((c) => (
                // 짧은 제목은 그대로 두고, 입력창 폭을 넘치면 긴 제목만 줄여서 ... 으로 생략한다
                <button key={c.id} style={{ flexShrink: c.title.length > 16 ? 1 : 0 }} onClick={() => openConversation(c.id)} title={c.title}>{c.title}</button>
              ))}
            </div>
          )}
        </section>
      )}
    </main>
  )
}
