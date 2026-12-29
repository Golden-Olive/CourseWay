import { STRONG_LEVEL } from '../analysis.js'

// 도시 아래 한 줄 요약: 기업을 고르기 전에는 내 역량, 고른 뒤에는 그 기업과의 비교
export default function StatBar({ summary, comparison }) {
  if (!comparison) {
    const { avg, strongCount, total, weakest } = summary
    return (
      <p className="ja-box ja-stats">
        <span>평균 역량 <b>{avg}</b>%</span>
        <span>{STRONG_LEVEL}% 이상 <b>{strongCount}</b> / {total}개</span>
        {weakest && <span>가장 먼저 보강할 역량 <b>{weakest.name}</b> {weakest.level}%</span>}
      </p>
    )
  }
  const { metCount, total, avgShortGap, biggestGap } = comparison
  return (
    <p className="ja-box ja-stats">
      <span>요구 역량 충족 <b>{metCount}</b> / {total}개</span>
      <span>평균 격차 <b>{avgShortGap}</b>%p</span>
      {biggestGap ? <span className="is-gap">가장 큰 격차 <b>{biggestGap.name}</b> <em>{biggestGap.gap}%p</em></span> : <span><b>모두 충족</b></span>}
    </p>
  )
}
