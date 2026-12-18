import { useEffect, useRef, useState } from 'react'
import { findAnswer, newConversation } from '../features/search/searchService.js'

// 검색: 질문 전에는 가운데 입력창(시작 화면), 질문하면 대화 화면으로 바뀐다
const PanelIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="3" /><path d="M9.5 4.5v15" /></svg>
)
const ClockIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></svg>
)
const SendIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6" /></svg>
)
const NewIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4.5H7a2.5 2.5 0 0 0-2.5 2.5v10A2.5 2.5 0 0 0 7 19.5h10a2.5 2.5 0 0 0 2.5-2.5v-5" /><path d="M17.5 3.5l3 3-7 7H10.5v-3z" /></svg>
)
const CapIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6.5l8-3.5 8 3.5-8 3.5z" /><path d="M7 8.5v5c0 1.5 2.2 3 5 3s5-1.5 5-3v-5" /></svg>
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

function Answer({ a, onAsk, onRoadmap }) {
  return (
    <div className="ans">
      <div className="ans-av" role="img" aria-label="길부기" />
      <div className="ans-col">
        <div className="ans-bubble">
          <p>
            {a.text.map((s, i) => (s.em ? <b key={i}>{s.t}</b> : <span key={i}>{s.t}</span>))}
          </p>
          {a.recommend && (
            <div className="rec">
              <div className="rec-head">
                <span><CapIcon />{a.recommend.title}</span>
                <button onClick={onRoadmap}>{a.recommend.link} ›</button>
              </div>
              <div className="rec-sems">
                {a.recommend.semesters.map((s) => (
                  <div className="rec-sem" key={s.term}>
                    <div className="rec-term">{s.term}<small>{s.courses.length}과목</small></div>
                    <ul>
                      {s.courses.map((c) => (
                        <li key={c.name}>{c.name}{c.tag && <em>{c.tag}</em>}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </div>
          )}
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
  const [activeId, setActiveId] = useState(null) // null: 시작 화면
  const [open, setOpen] = useState(false)
  const endRef = useRef(null)

  const active = conversations.find((c) => c.id === activeId)
  const messages = active?.messages ?? []

  // 질문을 대화에 붙이고(대화가 없으면 새로 만든다), 잠시 뒤 답을 채운다. 이어서 물은 대화는 목록 맨 위로 올린다
  function ask(q) {
    const conv = active ?? newConversation(q)
    const index = conv.messages.length
    setConversations((list) => [
      { ...conv, group: '오늘', messages: [...conv.messages, { question: q, answer: null }] },
      ...list.filter((c) => c.id !== conv.id),
    ])
    setActiveId(conv.id)
    setOpen(true)
    setTimeout(() => {
      setConversations((list) =>
        list.map((c) => (c.id === conv.id ? { ...c, messages: c.messages.map((m, i) => (i === index ? { ...m, answer: findAnswer(q) } : m)) } : c)),
      )
    }, 700)
  }

  function openConversation(id) {
    setActiveId(id)
    setOpen(true)
  }

  function startNew() {
    setActiveId(null)
  }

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
                {m.answer ? (
                  <Answer a={m.answer} onAsk={ask} onRoadmap={onRoadmap} />
                ) : (
                  <div className="ans">
                    <div className="ans-av" aria-hidden="true" />
                    <div className="ans-bubble typing" aria-label="답변을 찾는 중"><i /><i /><i /></div>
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
          {conversations.length > 0 && (
            <div className="s-recent" aria-label="최근 대화">
              <ClockIcon />
              {conversations.slice(0, 3).map((c) => (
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
