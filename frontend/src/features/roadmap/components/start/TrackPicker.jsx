import { useEffect, useState } from 'react'
import { TRACK_GROUPS } from '../../trackList.js'

const MAX = 2
const squash = (s) => s.replace(/\s+/g, '').toLowerCase()

// 트랙 2개 선택 창. 고른 트랙을 다시 누르면 취소되고, 2개를 고른 뒤 다른 트랙을 누르면 고르지 않고 안내만 띄운다.
export default function TrackPicker({ initial, onNext, onClose }) {
  const [picked, setPicked] = useState(initial)
  const [groupName, setGroupName] = useState(() => (TRACK_GROUPS.find((g) => g.tracks.some((t) => t.name === initial[0])) ?? TRACK_GROUPS[0]).name)
  const [query, setQuery] = useState('')
  const [blocked, setBlocked] = useState(0) // 3번째 트랙을 누른 횟수. 누를 때마다 안내가 다시 뜬다

  useEffect(() => {
    if (!blocked) return
    const t = setTimeout(() => setBlocked(0), 2500)
    return () => clearTimeout(t)
  }, [blocked])

  const toggle = (name) => {
    if (picked.includes(name)) {
      setPicked(picked.filter((n) => n !== name))
      setBlocked(0)
    } else if (picked.length < MAX) setPicked([...picked, name])
    else setBlocked((n) => n + 1)
  }

  const group = TRACK_GROUPS.find((g) => g.name === groupName)
  const q = squash(query)
  const results = q ? TRACK_GROUPS.flatMap((g) => g.tracks.filter((t) => squash(t.name).includes(q)).map((t) => ({ ...t, group: g.name }))) : []

  const trackProps = (name) => ({
    role: 'checkbox',
    tabIndex: 0,
    'aria-checked': picked.includes(name),
    className: picked.includes(name) ? 'on' : undefined,
    onClick: () => toggle(name),
    onKeyDown: (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return
      e.preventDefault()
      toggle(name)
    },
  })

  return (
    <div className="jp">
      <div className="jp-top">
        <h2 id="modal-title">트랙 2개를 선택하세요.</h2>
        <button className="jp-x" aria-label="닫기" onClick={onClose}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M5 5l14 14M19 5L5 19" />
          </svg>
        </button>
      </div>

      <label className="jp-search">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="M20 20l-4-4" />
        </svg>
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="트랙 이름을 검색하세요  예) 웹공학" aria-label="트랙 이름 검색" autoComplete="off" />
        {query && (
          <button type="button" className="clear" onClick={() => setQuery('')}>
            지우기 ✕
          </button>
        )}
      </label>

      {q ? (
        <div className="jp-res">
          <div className="rh">검색 결과 {results.length}개</div>
          {results.length ? (
            <ul>
              {results.map((t) => (
                <li key={t.name} {...trackProps(t.name)}>
                  <b>{t.name}</b>
                  <span>{t.group}</span>
                </li>
              ))}
            </ul>
          ) : (
            <div className="jp-empty">'{query}'에 맞는 트랙이 없어요</div>
          )}
        </div>
      ) : (
        <div className="jp-cols">
          <div className="jp-col">
            <h3>구분</h3>
            <ul>
              {TRACK_GROUPS.map((g) => (
                <li key={g.name} className={g.name === groupName ? 'on' : g.tracks.some((t) => picked.includes(t.name)) ? 'has-picked' : undefined} onClick={() => setGroupName(g.name)}>
                  {g.name}
                  <span className="n">{g.tracks.length}</span>
                  <svg className="chev" viewBox="0 0 14 14" aria-hidden="true">
                    <path d="M5 2l5 5-5 5" />
                  </svg>
                </li>
              ))}
            </ul>
          </div>
          <div className="jp-col jobs">
            <h3>
              트랙 <span>{group.tracks.length}개</span>
            </h3>
            <ul>
              {group.tracks.map((t) => (
                <li key={t.name} {...trackProps(t.name)}>
                  {t.name}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="jp-foot">
        <div className="jp-path">
          {picked.length === 0 && (
            <>
              {group.name}
              <i>›</i>
            </>
          )}
          {picked.map((name, i) => (
            <span key={name} className="picked">
              {i > 0 && <i>·</i>}
              <b>{name}</b>
            </span>
          ))}
          {picked.length < MAX && <span className="hint">{picked.length ? '트랙을 1개 더 선택하세요' : '트랙을 선택하세요'}</span>}
        </div>
        <button className={picked.length === MAX ? 'jp-go' : 'jp-go off'} disabled={picked.length !== MAX} onClick={() => onNext(picked)}>
          시작 →
        </button>
      </div>
      {blocked > 0 && (
        <p key={blocked} className="jp-toast" role="alert">
          트랙은 2개까지 고를 수 있어요. 바꾸려면 고른 트랙을 다시 눌러 취소해 주세요.
        </p>
      )}
    </div>
  )
}
