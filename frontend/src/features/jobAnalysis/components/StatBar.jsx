import { CheckIcon, LayersIcon, TargetIcon, TrendIcon, WarnIcon } from './icons.jsx'
import { STRONG_LEVEL } from '../analysis.js'

function Stat({ icon, label, children, tone }) {
  return (
    <div className={`ja-stat ${tone ? `is-${tone}` : ''}`}>
      {icon}
      <div>
        <div className="ja-stat-label">{label}</div>
        <div className="ja-stat-value">{children}</div>
      </div>
    </div>
  )
}

// 왼쪽 아래 지표 3칸: 기업을 고르기 전에는 내 역량 요약, 고른 뒤에는 그 기업과의 비교
export default function StatBar({ summary, comparison }) {
  if (!comparison) {
    return (
      <div className="ja-stats">
        <Stat icon={<TargetIcon className="ja-stat-ico" />} label="평균 역량">
          <b>{summary.avg}</b>
          <small>%</small>
        </Stat>
        <Stat icon={<TrendIcon className="ja-stat-ico" />} label={`${STRONG_LEVEL}% 이상 달성`}>
          <b>{summary.strongCount}</b>
          <small> / {summary.total}</small>
        </Stat>
        <Stat icon={<WarnIcon className="ja-stat-ico" />} label="가장 먼저 보강할 역량" tone="warn">
          {summary.weakest && (
            <>
              <strong>{summary.weakest.name}</strong> <em>{summary.weakest.level}%</em>
            </>
          )}
        </Stat>
      </div>
    )
  }
  const worst = comparison.biggestGap
  return (
    <div className="ja-stats">
      <Stat icon={<CheckIcon className="ja-stat-ico is-ok" />} label="요구 역량 충족">
        <b>{comparison.metCount}</b>
        <small> / {comparison.total}</small>
      </Stat>
      <Stat icon={<LayersIcon className="ja-stat-ico" />} label="평균 격차">
        <b>{comparison.avgShortGap > 0 ? `+${comparison.avgShortGap}` : comparison.avgShortGap}</b>
        <small>%p</small>
      </Stat>
      <Stat icon={<WarnIcon className="ja-stat-ico" />} label="가장 큰 격차" tone="warn">
        {worst ? (
          <>
            <strong>{worst.name}</strong> <em>{worst.gap}%p</em>
          </>
        ) : (
          <strong className="is-ok">모두 충족</strong>
        )}
      </Stat>
    </div>
  )
}
