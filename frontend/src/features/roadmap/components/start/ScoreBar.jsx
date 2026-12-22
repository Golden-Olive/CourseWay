const CELLS = 10

// 10칸으로 나뉜 적합도 막대. score는 0~10이고 소수점만큼 칸 일부를 채운다 (9.5 → 9칸 + 반 칸)
export default function ScoreBar({ score }) {
  const value = Math.min(CELLS, Math.max(0, score))
  return (
    <span className="score">
      <span className="score-cells" role="img" aria-label={`적합도 10점 만점에 ${Number(value.toFixed(2))}점`}>
        {Array.from({ length: CELLS }, (_, i) => (
          <i key={i}>
            <i style={{ width: `${Math.min(1, Math.max(0, value - i)) * 100}%` }} />
          </i>
        ))}
      </span>
      <span aria-hidden="true">적합도</span>
    </span>
  )
}
