import { useEffect, useState } from 'react'
import MatchCarousel from './MatchCarousel.jsx'

// 추천 결과 화면 (추천 트랙 조합 / 추천 직업 목록 공통)
//   load: 추천 카드를 받아 오는 함수. 처음 한 번만 부른다
//   back: 오른쪽 위 버튼 { label, onClick }, fallback: 추천을 보여 줄 수 없을 때의 다음 행동 { label, onClick }
export default function MatchStep({ target, title, desc, load, renderHead, onPick, back, fallback }) {
  const [cards, setCards] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    let alive = true
    load()
      .then((list) => alive && setCards(list))
      .catch((e) => {
        console.info('[api] 추천 결과를 불러오지 못함:', e.message)
        if (alive) setError(e)
      })
    return () => {
      alive = false
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const message = error
    ? error.status === 404
      ? '추천 데이터가 아직 준비되지 않았어요.'
      : '추천 결과를 불러오지 못했어요. 서버가 켜져 있는지 확인해 주세요.'
    : cards?.length === 0
      ? '추천 결과가 없어요.'
      : null

  return (
    <div className="match">
      <div className="match-top">
        <h2 id="modal-title">
          <em>{target}</em> {title}
        </h2>
        <button type="button" className="match-back" onClick={back.onClick}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
          {back.label}
        </button>
      </div>
      {message ? (
        <div className="match-empty" role="status">
          <p>{message}</p>
          <button type="button" className="jp-go" onClick={fallback.onClick}>
            {fallback.label}
          </button>
        </div>
      ) : cards ? (
        <>
          <p className="match-desc">{desc}</p>
          <MatchCarousel cards={cards} renderHead={renderHead} onPick={onPick} />
        </>
      ) : (
        <div className="match-empty" role="status">
          <p>추천 결과를 불러오는 중이에요</p>
        </div>
      )}
    </div>
  )
}
