// 결과를 기다리는 동안의 화면: 학기 길을 닮은 선을 따라 파란 구간이 지나간다. note: 오래 걸릴 때의 설명(선택)
export default function Loading({ text, note }) {
  return (
    <div className="flow-loading" role="status">
      <svg viewBox="0 0 160 40" aria-hidden="true">
        <path d={ROAD} />
        <path d={ROAD} className="run" pathLength="100" />
        {[[8, 26], [56, 14], [104, 26], [152, 14]].map(([x, y], i) => (
          <circle key={x} cx={x} cy={y} r="5" style={{ '--i': i }} />
        ))}
      </svg>
      <p>{text}</p>
      {note && <small>{note}</small>}
    </div>
  )
}
const ROAD = 'M8 26C24 26 40 14 56 14S88 26 104 26S136 14 152 14'
