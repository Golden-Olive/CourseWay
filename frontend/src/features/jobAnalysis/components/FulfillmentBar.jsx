import { GOOD_FULFILLMENT } from '../analysis.js'

// 종합 충족률: 막대 + "6개 중 n개 충족" + 큰 숫자
export default function FulfillmentBar({ comparison }) {
  if (!comparison) {
    return (
      <div className="ja-fulfill is-empty">
        <span className="ja-fulfill-label">종합 충족률</span>
        <div className="ja-fulfill-track" />
        <span className="ja-fulfill-count">선택 전</span>
        <span className="ja-fulfill-num">—<small>%</small></span>
      </div>
    )
  }
  const { fulfillment, metCount, total } = comparison
  const tone = fulfillment >= GOOD_FULFILLMENT ? 'is-good' : 'is-warn'
  return (
    <div className={`ja-fulfill ${tone}`}>
      <span className="ja-fulfill-label">종합 충족률</span>
      <div className="ja-fulfill-track" role="progressbar" aria-valuenow={fulfillment} aria-valuemin={0} aria-valuemax={100} aria-label="종합 충족률">
        <div className="ja-fulfill-fill" style={{ width: `${fulfillment}%` }} />
      </div>
      <span className="ja-fulfill-count">
        {total}개 중 {metCount}개 충족
      </span>
      <span className="ja-fulfill-num">
        {fulfillment}
        <small>%</small>
      </span>
    </div>
  )
}
