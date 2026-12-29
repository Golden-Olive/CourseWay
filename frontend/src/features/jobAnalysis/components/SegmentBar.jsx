const CELLS = Array.from({ length: 10 }, (_, i) => i * 10) // 칸마다 시작하는 %

// 10칸 막대 (진로로드맵의 적합도 막대와 같은 모양). 한 칸이 10%이고 마지막 칸은 남은 값만큼만 채운다 (48% → 4칸 + 8할)
export default function SegmentBar({ value }) {
  return (
    <span className="ja-seg" aria-hidden="true">
      {CELLS.map((start) => (
        <i key={start} style={{ '--p': `${Math.min(100, Math.max(0, (value - start) * 10))}%` }} />
      ))}
    </span>
  )
}
