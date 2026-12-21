import { isFilled, isMajor } from '../kinds.js'

// 이수구분 딱지. 채움(전필·전기) / 테두리(전선) / 교필 / 일선, 색은 1·2트랙. 학기 카드 목록과 학기 상세 카드가 같이 쓴다.
// 추천 트랙 밖(또는 직업에 추천 트랙이 없을 때)의 전공 과목은 트랙 색 없이 전필(채움)·전선(테두리)만 구분한다(mj).
export default function Kind({ type, track }) {
  const cls = track === null ? (type === '교필' ? 'gp' : isMajor(type) ? `mj ${isFilled(type) ? 'f' : 'o'}` : 'il') : `t${track + 1} ${isFilled(type) ? 'f' : 'o'}`
  return <i className={`tg ${cls}`}>{type}</i>
}
