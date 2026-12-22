import thinking from '../../loading/thinking.svg'
import roadmap from '../../loading/roadmap.svg'
import change from '../../loading/change.svg'

// 결과를 기다리는 동안의 화면. note: 오래 걸릴 때의 설명(선택)
//   scene: 어떤 그림을 보여 줄지 (사용자가 준 SVG 세 개. 움직임은 SVG 안에 들어 있다)
//     thinking 추천 트랙·직업을 분석할 때 / roadmap 로드맵을 만들 때 / change 상상로드에서 트랙·직업을 바꿀 때
const SCENES = { thinking, roadmap, change }

export default function Loading({ text, note, scene = 'thinking' }) {
  return (
    <div className="flow-loading" role="status">
      <img src={SCENES[scene] ?? thinking} alt="" />
      <p>{text}</p>
      {note && <small>{note}</small>}
    </div>
  )
}
