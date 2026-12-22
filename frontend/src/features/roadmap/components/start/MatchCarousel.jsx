import { useRef, useState } from 'react'
import ScoreBar from './ScoreBar.jsx'

const PER_PAGE = 3
const DRAG_MIN = 6 // 이만큼(px) 움직여야 끌기로 본다. 그보다 작으면 카드 클릭

const Arrow = ({ dir, ...props }) => (
  <button type="button" className={`mc-arrow ${dir}`} {...props}>
    <svg viewBox="0 0 36 36" aria-hidden="true">
      <path d={dir === 'prev' ? 'M20 12l-6 6 6 6' : 'M16 12l6 6-6 6'} />
    </svg>
  </button>
)

// 추천 결과 카드(최대 9개)를 3개씩 넘겨 보거나, 마우스로 잡고 옆으로 끌어 한 장씩 옮겨 본다. 카드 위쪽(트랙 조합 또는 직업명)은 renderHead로 받는다.
export default function MatchCarousel({ cards, renderHead, onPick }) {
  const [start, setStart] = useState(0) // 화면 맨 왼쪽 카드 번호
  const last = Math.max(0, cards.length - PER_PAGE)
  const listRef = useRef(null)
  const press = useRef(null) // 누른 자리 { x, stride: 카드 한 장의 이동 거리(px), moved: 끌기 시작했는가 }
  const [pos, setPos] = useState(null) // 끄는 동안의 왼쪽 끝 위치(카드 단위, 소수). 끌지 않으면 null
  const at = pos ?? start
  const posOf = (e) => Math.min(last, Math.max(0, start - (e.clientX - press.current.x) / press.current.stride))

  const onPointerDown = (e) => {
    if (e.button !== 0 || !last) return
    const [a, b] = listRef.current.children
    press.current = { x: e.clientX, stride: b.getBoundingClientRect().left - a.getBoundingClientRect().left, moved: false }
  }
  const onPointerMove = (e) => {
    const p = press.current
    if (!p) return
    if (!e.buttons) return endDrag() // 끌기 전에 창 밖에서 놓은 경우
    if (!p.moved) {
      if (Math.abs(e.clientX - p.x) < DRAG_MIN) return
      p.moved = true
      e.currentTarget.setPointerCapture(e.pointerId)
    }
    setPos(posOf(e))
  }
  const endDrag = () => {
    press.current = null
    setPos(null)
  }
  // 가장 가까운 카드에 맞춰 멈춘다. 조금만 밀어도(카드 폭의 1/5) 민 쪽으로 한 장은 넘어간다
  const onPointerUp = (e) => {
    if (press.current?.moved) {
      const d = posOf(e) - start
      setStart(start + Math.sign(d) * Math.floor(Math.abs(d) + 0.8))
      // 놓을 때 이어서 오는 click이 카드를 고르지 않도록, 그 click이 지나간 뒤에 끌기를 끝낸다
      setTimeout(() => (press.current = null))
      setPos(null)
    } else press.current = null
  }
  const onClickCapture = (e) => press.current?.moved && e.stopPropagation()
  const go = (d) => setStart((s) => Math.min(last, Math.max(0, s + d * PER_PAGE)))

  return (
    <div className={pos === null ? 'mc' : 'mc drag'} style={{ '--start': at, '--count': cards.length, '--shown': Math.min(PER_PAGE, cards.length) }}>
      <div className="mc-view" onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={endDrag} onClickCapture={onClickCapture}>
        <ul ref={listRef} className="mc-list">
          {cards.map((c, i) => {
            const shown = i >= Math.round(at) && i < Math.round(at) + PER_PAGE
            return (
              <li key={c.id} className={shown ? undefined : 'off'} aria-hidden={!shown}>
                {/* 옆에 살짝 보이는 카드를 누르면 고르지 않고 그쪽으로 넘긴다 */}
                <button type="button" className="mc-card" tabIndex={shown ? 0 : -1} onClick={() => (shown ? onPick(c) : go(i < at ? -1 : 1))}>
                  <span className="mc-head">{renderHead(c)}</span>
                  <ScoreBar score={c.score} />
                  <span className="mc-line" />
                  <b className="mc-why">추천 이유</b>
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
