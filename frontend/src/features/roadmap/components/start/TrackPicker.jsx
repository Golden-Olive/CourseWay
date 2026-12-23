import { useEffect, useState } from 'react'
import BackButton from './BackButton.jsx'

const MAX = 2
const squash = (s) => s.replace(/\s+/g, '').toLowerCase()

// 트랙 2개 또는 학과 1개 선택 창(서버의 세트 규칙). 고른 것을 다시 누르면 취소되고, 규칙에 맞지 않는 것을 더 누르면 고르지 않고 안내만 띄운다.
//   groups: 구분별 트랙 목록([{ name, tracks: [{ code, name, isDept }] }]). null이면 아직 불러오는 중, failed: 목록을 받지 못함, onBack: 시작 모달 첫 화면으로 돌아가기
export default function TrackPicker({ groups, failed = false, initial, onNext, onBack }) {
  const [picked, setPicked] = useState(initial)
  const [groupName, setGroupName] = useState(null) // 펼친 구분. 고르기 전에는 이미 고른 트랙이 있는 구분(없으면 첫 구분)
  const [query, setQuery] = useState('')
  const [blocked, setBlocked] = useState({ n: 0, text: '' }) // 더 고를 수 없는 것을 누른 횟수와 안내. 누를 때마다 안내가 다시 뜬다

  useEffect(() => {
    if (!blocked.n) return
    const t = setTimeout(() => setBlocked({ n: 0, text: '' }), 2500)
    return () => clearTimeout(t)
  }, [blocked])

  const has = (t) => picked.some((p) => p.code === t.code)
  const done = picked.length === MAX || picked[0]?.isDept
  const toggle = (t) => {
    if (!q) setGroupName(group.name) // 고른 것을 취소해도 펼친 구분이 바뀌지 않게
    if (has(t)) {
      setPicked(picked.filter((p) => p.code !== t.code))
      setBlocked({ n: 0, text: '' })
    } else if (!done && !(picked.length && t.isDept)) setPicked([...picked, t])
    else {
      const text = t.isDept || picked[0].isDept ? '학과는 1개만, 다른 트랙 없이 고를 수 있어요.' : '트랙은 2개까지 고를 수 있어요.'
      setBlocked((b) => ({ n: b.n + 1, text: `${text} 바꾸려면 고른 항목을 다시 눌러 취소해 주세요.` }))
    }
  }

  const list = groups ?? []
  const group = list.find((g) => g.name === groupName) ?? list.find((g) => g.tracks.some(has)) ?? list[0]
  const q = squash(query)
  const results = q ? list.flatMap((g) => g.tracks.filter((t) => squash(t.name).includes(q)).map((t) => ({ ...t, group: g.name }))) : []

  const trackProps = (t) => ({
    role: 'checkbox',
    tabIndex: 0,
    'aria-checked': has(t),
    className: has(t) ? 'on' : undefined,
    onClick: () => toggle(t),
    onKeyDown: (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return
      e.preventDefault()
      toggle(t)
    },
  })

  return (
    <div className="jp">
      <div className="jp-top">
        <h2 id="modal-title">트랙 또는 학과를 선택하세요.</h2>
        <BackButton label="시작 방법 다시 선택하기" onClick={onBack} />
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
      {failed && <p className="jp-notice">서버에서 트랙 목록을 불러오지 못했어요. 서버가 켜져 있는지 확인해 주세요.</p>}

      {!groups ? (
        <p className="picker-loading">트랙 목록을 불러오는 중이에요</p>
      ) : q ? (
        <div className="jp-res">
          <div className="rh">검색 결과 {results.length}개</div>
          {results.length ? (
            <ul>
              {results.map((t) => (
                <li key={t.code} {...trackProps(t)}>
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
              {list.map((g) => (
                <li key={g.name} className={g === group ? 'on' : g.tracks.some(has) ? 'has-picked' : undefined} onClick={() => setGroupName(g.name)}>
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
              트랙 <span>{group?.tracks.length ?? 0}개</span>
            </h3>
            <ul>
              {group?.tracks.map((t) => (
                <li key={t.code} {...trackProps(t)}>
                  {t.name}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="jp-foot">
        <div className="jp-path">
          {picked.length === 0 && group && (
            <>
              {group.name}
              <i>›</i>
            </>
          )}
          {picked.map((t, i) => (
            <span key={t.code} className="picked">
              {i > 0 && <i>·</i>}
              <b>{t.name}</b>
              <button type="button" className="pk-x" aria-label={`${t.name} 선택 취소`} onClick={() => toggle(t)}>
                <svg viewBox="0 0 10 10" aria-hidden="true">
                  <path d="M2.5 2.5l5 5M7.5 2.5l-5 5" />
                </svg>
              </button>
            </span>
          ))}
          {!done && <span className="hint">{picked.length ? '트랙을 1개 더 선택하세요' : '트랙을 선택하세요'}</span>}
        </div>
        <button className={done ? 'jp-go' : 'jp-go off'} disabled={!done} onClick={() => onNext(picked)}>
          시작 →
        </button>
      </div>
      {blocked.n > 0 && (
        <p key={blocked.n} className="jp-toast" role="alert">
          {blocked.text}
        </p>
      )}
    </div>
  )
}
