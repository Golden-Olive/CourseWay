import { useEffect, useState } from 'react'
import { ANALYSIS_FAILED } from '../../api.js'
import BackButton from './BackButton.jsx'
import Loading from './Loading.jsx'
import MatchCarousel from './MatchCarousel.jsx'

// 추천 결과 화면 (추천 트랙 조합 / 추천 직업 목록 공통)
//   load({ onAnalyzing, isAlive }): 추천 카드를 받아 오는 함수. 처음 한 번만 부르고, 서버가 직업을 분석하는 동안은 onAnalyzing을 부르고 기다린다
//   back: 오른쪽 위 버튼 { label, onClick }, fallback: 추천을 보여 줄 수 없을 때의 다음 행동 { label, onClick }
export default function MatchStep({ target, title, desc, load, renderHead, onPick, back, fallback }) {
  const [cards, setCards] = useState(null)
  const [error, setError] = useState(null)
  const [analyzing, setAnalyzing] = useState(false)
  useEffect(() => {
    let alive = true
    load({ onAnalyzing: () => setAnalyzing(true), isAlive: () => alive })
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
    ? error.status === ANALYSIS_FAILED
      ? '이 직업을 분석하지 못했어요. 다시 선택하면 다시 시도해요.'
      : '추천 결과를 불러오지 못했어요.'
    : cards?.length === 0
      ? '추천 결과가 없어요.'
      : null

  return (
    <div className="match">
      <div className="match-top">
        <h2 id="modal-title">
          <em>{target}</em> {title}
        </h2>
        <BackButton label={back.label} onClick={back.onClick} />
      </div>
      {message ? (
        <div className="match-empty" role="status">
          <p>{message}</p>
          <button type="button" className="jp-go" onClick={fallback.onClick}>
            {fallback.label}
          </button>
        </div>
      ) : cards ? (
        <div className="match-list">
          <p className="match-desc">{desc}</p>
          <MatchCarousel cards={cards} renderHead={renderHead} onPick={onPick} />
        </div>
      ) : (
        <div className="match-empty">
          <Loading text="분석 중..." note={analyzing} scene="thinking" />
        </div>
      )}
    </div>
  )
}
