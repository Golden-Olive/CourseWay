import { useState } from 'react'
import ScoreBar from './ScoreBar.jsx'

const PER_PAGE = 3

const Arrow = ({ dir, ...props }) => (
  <button type="button" className={`mc-arrow ${dir}`} {...props}>
    <svg viewBox="0 0 36 36" aria-hidden="true">
      <path d={dir === 'prev' ? 'M20 12l-6 6 6 6' : 'M16 12l6 6-6 6'} />
    </svg>
  </button>
)

// 추천 결과 카드(최대 9개)를 3개씩 넘겨 본다. 카드 위쪽(트랙 조합 또는 직업명)은 renderHead로 받는다.
export default function MatchCarousel({ cards, renderHead, onPick }) {
  const [start, setStart] = useState(0) // 화면 맨 왼쪽 카드 번호
  const last = Math.max(0, cards.length - PER_PAGE)
  const go = (d) => setStart((s) => Math.min(last, Math.max(0, s + d * PER_PAGE)))

  return (
    <div className="mc" style={{ '--start': start, '--count': cards.length, '--shown': Math.min(PER_PAGE, cards.length) }}>
      <div className="mc-view">
        <ul className="mc-list">
          {cards.map((c, i) => {
            const shown = i >= start && i < start + PER_PAGE
            return (
              <li key={c.id} className={shown ? undefined : 'off'} aria-hidden={!shown}>
                {/* 옆에 살짝 보이는 카드를 누르면 고르지 않고 그쪽으로 넘긴다 */}
                <button type="button" className="mc-card" tabIndex={shown ? 0 : -1} onClick={() => (shown ? onPick(c) : go(i < start ? -1 : 1))}>
                  <span className="mc-head">{renderHead(c)}</span>
                  <ScoreBar score={c.score} />
                  <span className="mc-line" />
                  <b className="mc-title">{c.title}</b>
                  <span className="mc-reason">{c.reason}</span>
                </button>
              </li>
            )
          })}
        </ul>
      </div>
      <Arrow dir="prev" aria-label="이전 추천 보기" disabled={start === 0} onClick={() => go(-1)} />
      <Arrow dir="next" aria-label="다음 추천 보기" disabled={start === last} onClick={() => go(1)} />
      <div className="mc-bar" role="img" aria-label={`전체 ${cards.length}개 중 ${start + 1}~${Math.min(start + PER_PAGE, cards.length)}번째`}>
        <i />
      </div>
    </div>
  )
}
