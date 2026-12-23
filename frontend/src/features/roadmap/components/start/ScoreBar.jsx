const CELLS = 10
const CELL = 13 // 칸 너비와 간격의 비율 (startFlow.css .score-cells와 같은 값, px)
const GAP = 4

// 10칸으로 나뉜 적합도 막대. score는 0~10이고 소수점만큼 칸 일부를 채운다 (9.5 → 9칸 + 반 칸)
//   색칠한 10칸을 점수 위치까지만 보이게 잘라, 칸과 간격이 찌그러지지 않고 왼쪽부터 채워진다
//   hideLabel: 오른쪽 '적합도' 글자를 빼고 막대만 그린다 (부르는 쪽이 글자를 따로 둘 때)
export default function ScoreBar({ score, hideLabel = false }) {
  const value = Math.min(CELLS, Math.max(0, score))
  const end = (value * CELL + Math.min(CELLS - 1, Math.floor(value)) * GAP) / (CELLS * CELL + (CELLS - 1) * GAP)
  const cells = Array.from({ length: CELLS }, (_, i) => <i key={i} />)
  return (
    <span className="score">
      <span className="score-cells" role="img" aria-label={`적합도 10점 만점에 ${Number(value.toFixed(2))}점`}>
        {cells}
        <span className="score-fill" style={{ clipPath: `inset(0 ${(1 - end) * 100}% 0 0)` }}>
          {cells}
        </span>
      </span>
      {!hideLabel && <span aria-hidden="true">적합도</span>}
    </span>
  )
}
