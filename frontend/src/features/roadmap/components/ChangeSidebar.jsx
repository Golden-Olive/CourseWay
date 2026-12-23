import { useEffect, useState } from 'react'
import { getJobMatches } from '../recommendApi.js'

// 상상로드 왼쪽에서 열리는 '로드맵 변경' 사이드바. 화면을 떠나지 않고 트랙 조합이나 직업을 바꾼다.
//   트랙 조합 탭: 지금 직업의 추천 세트 (이미 받아 둔 jobSets를 그대로 쓴다)
//   직업 탭: 지금 세트의 추천 직업 (GET /sangsang/track/jobs, 탭을 처음 열 때만 요청)
//   kind: 무엇을 고르는 사이드바인지. 직업으로 시작했으면 'tracks'(추천 트랙 조합), 트랙으로 시작했으면 'jobs'(추천 직업)
//   onApply({ set }) 또는 onApply({ jobId }): 아래 버튼을 눌러 바꿀 때, onRestart: 처음부터 새로 만들기
const TIP_EDGE = 120 // 말풍선이 화면 위아래에 붙지 않게 두는 여백(px)
// 적합도 막대 색: 카드 순서가 아니라 점수(%)가 속한 구간으로 정하는 단색(그라데이션 없음). 같은 구간이면 늘 같은 색
//   90~100 → 9~10칸 / 70~89 → 7~8칸 / 50~69 → 5~6칸 / 30~49 → 3~4칸 / 1~29 → 1~2칸
const FILL_STEPS = [[90, '#1d4ed8'], [70, '#2563eb'], [50, '#3b82f6'], [30, '#60a5fa'], [0, '#93c5fd']]
const fillOf = (pct) => FILL_STEPS.find(([min]) => pct >= min)[1]
const SEPARATORS = Array.from({ length: 9 }, (_, i) => (i + 1) * 10) // 10칸을 나누는 선의 위치(%)

export default function ChangeSidebar({ open, onToggle, kind = 'tracks', jobId, jobName, set, setName, sets, onApply, onRestart }) {
  const [pick, setPick] = useState(null) // 고른 카드. null이면 지금 적용된 것
  const [jobs, setJobs] = useState(null) // 직업 탭 { list, failed }
  const [tip, setTip] = useState(null) // 말풍선 { text, top }

  // 닫으면 고른 것을 처음 상태로 되돌린다
  useEffect(() => {
    if (open) return
    setPick(null)
    setTip(null)
  }, [open])
  useEffect(() => setJobs(null), [set]) // 세트가 바뀌면 추천 직업을 다시 받는다

  const onTracks = kind === 'tracks'

  // 추천 직업을 고르는 사이드바면 처음 열 때만 받아 온다 (같은 세트의 요청은 recommendApi가 기억한다)
  useEffect(() => {
    if (!open || onTracks || jobs || !set) return
    let alive = true
    getJobMatches(set)
      .then((list) => alive && setJobs({ list, failed: false }))
      .catch((e) => {
        console.info('[api] 추천 직업을 불러오지 못함:', e.message)
        if (alive) setJobs({ list: [], failed: true })
      })
    return () => {
      alive = false
    }
  }, [open, onTracks, jobs, set])

  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && onToggle(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onToggle])

  const cards = onTracks
    ? (sets ?? []).map((s) => ({
        id: s.set,
        rows: s.tracks.map((t, i) => [s.kind === '학과' ? '학과' : `${i + 1}트랙`, t.name]),
        score: s.score * 10,
        reason: s.reason,
      }))
    : (jobs?.list ?? []).map((j) => ({ id: j.id, rows: [[null, j.name]], score: j.score, reason: j.reason }))
  const now = onTracks ? set : jobId
  const chosen = pick ?? now
  const waiting = onTracks ? !sets : !jobs
  const message = waiting
    ? `추천 ${onTracks ? '트랙 조합' : '직업'}을 불러오는 중이에요`
    : (!onTracks && jobs.failed) || !cards.length
      ? `추천 ${onTracks ? '트랙 조합' : '직업'}을 ${!onTracks && jobs.failed ? '불러오지 못했어요' : '찾지 못했어요'}`
      : null

  const showTip = (card, el) => {
    if (!card.reason) return
    const r = el.getBoundingClientRect()
    setTip({ text: card.reason, top: Math.min(Math.max((r.top + r.bottom) / 2, TIP_EDGE), window.innerHeight - TIP_EDGE) })
  }
  return (
    <>
      {open && <div className="cs-dim" onMouseDown={() => onToggle(false)} />}
      <div className={open ? 'cs open' : 'cs'}>
        <button type="button" className="cs-tab" aria-expanded={open} aria-label={`로드맵 변경 ${open ? '닫기' : '열기'}`} onClick={() => onToggle(!open)}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M15 6l-6 6 6 6" />
          </svg>
        </button>
        <div className="cs-in" aria-hidden={!open} {...(open ? {} : { inert: '' })}>
          <div className="cs-top">
            <h2>로드맵 변경</h2>
          </div>

          <p className="cs-base">
            <b>{onTracks ? jobName : setName}</b>
            {!message && <small>총 {cards.length}개</small>}
          </p>

          <div className={onTracks ? 'cs-list' : 'cs-list jobs'} onMouseLeave={() => setTip(null)}>
            {message ? (
              <p className="cs-status" role="status">{message}</p>
            ) : (
              cards.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  className={`cs-card${c.id === chosen ? ' on' : ''}`}
                  aria-pressed={c.id === chosen}
                  onClick={() => setPick(c.id)}
                  onMouseEnter={(e) => showTip(c, e.currentTarget)}
                  onFocus={(e) => showTip(c, e.currentTarget)}
                  onMouseLeave={() => setTip(null)}
                  onBlur={() => setTip(null)}
                >
                  <span className="cs-rows">
                    {c.rows.map(([label, name], i) => (
                      <span key={i} className="cs-row">
                        {label && <small>{label}</small>}
                        <b>{name}</b>
                      </span>
                    ))}
                  </span>
                  <span className="cs-row cs-score">
                    <small>적합도</small>
                    <span
                      className="cs-bar"
                      role="img"
                      aria-label={`적합도 10점 만점에 ${Number(Math.min(10, Math.max(0, c.score)).toFixed(2))}점`}
                      style={{ '--w': `${Math.min(100, Math.max(0, c.score * 10))}%`, '--rank': fillOf(c.score * 10) }}
                    >
                      {SEPARATORS.map((left) => (
                        <i key={left} style={{ left: `${left}%` }} />
                      ))}
                    </span>
                  </span>
                  {c.id === chosen && (
                    <svg className="cs-check" viewBox="0 0 24 24" role="img" aria-label="선택됨">
                      <circle cx="12" cy="12" r="12" />
                      <path d="M7 12.2l3.3 3.3L17 8.5" />
                    </svg>
                  )}
                </button>
              ))
            )}
          </div>

          <div className="cs-foot">
            <button type="button" className="cs-go" disabled={chosen === now || !chosen} onClick={() => onApply(onTracks ? { set: chosen } : { jobId: chosen })}>
              이 {onTracks ? '조합' : '직업'}으로 로드맵 만들기
            </button>
            <button type="button" className="cs-new" onClick={onRestart}>
              처음부터 새로 만들기
            </button>
          </div>
        </div>
      </div>
      {open && tip && (
        <div className="cs-tip" style={{ top: tip.top }} role="tooltip">
          <b>추천 이유</b>
          <p>{tip.text}</p>
        </div>
      )}
    </>
  )
}
