// 로그인 전 첫 화면에서 상상부기가 걸어오는 그림 (부기 + 발자국 + 그림자).
// 걸어오는 애니메이션 자체는 styles/base.css의 .intro 규칙을 쓰고, 이 컴포넌트는 모양만 그린다.

// 한 걸음 시간(초). styles/base.css의 --step과 같은 값으로 맞춘다
export const STEP = 0.3
export const WALK = STEP * 4 // 다 걸어오는 데 걸리는 시간

// 한 걸음이 시작될 때 발이 땅에 닿고 발자국이 찍힌다.
// x, y, w는 부기 그림 기준 %, s는 그 시점에 부기가 아직 남은 걸음 수, t는 찍히는 시각
const FOOTPRINTS = [
  { k: 1, x: 45, y: 95.2, w: 18, s: 4, t: 0 },
  { k: 2, x: 45, y: 97, w: 18, s: 3, t: STEP },
  { k: 3, x: 45, y: 95.2, w: 18, s: 2, t: STEP * 2 },
  { k: 4, x: 45, y: 97, w: 18, s: 1, t: STEP * 3 },
]

export default function Walker() {
  return (
    <div className="walker">
      {FOOTPRINTS.map((f) => (
        <span
          key={f.k}
          className="foot"
          style={{ left: `calc(${f.x}% + ${f.s} * var(--stride))`, top: `${f.y}%`, width: `${f.w}%`, '--t': `${f.t}s` }}
        />
      ))}
      <div className="bugi-layer">
        <div className="shadow" />
        <div className="bugi" role="img" aria-label="걸어오는 상상부기">
          {['c1', 'c2', 'p1', 'p2', 's'].map((p) => (
            <img key={p} className={`pose pose-${p}`} src={`/pose-${p}.png`} alt="" />
          ))}
        </div>
      </div>
    </div>
  )
}
