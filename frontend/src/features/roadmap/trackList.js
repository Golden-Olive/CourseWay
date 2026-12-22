// 트랙 선택 화면의 구분(학부·단과대)과 트랙. 트랙 목록을 주는 API가 없어 backend/input/hansung_depts_tracks.csv를 옮겨 둔 것.
//   이름은 지식그래프(backend/output/nodes/track)의 표기를 따른다. 교양·외부 과정과 소속이 '미분류'인 항목은 뺐다.
import { byName } from '../../shared/sort.js'

const GROUPS = {
  컴퓨터공학부: ['모바일소프트웨어트랙', '빅데이터트랙', '디지털콘텐츠·가상현실트랙', '웹공학트랙'],
  기계전자공학부: ['전자트랙', '시스템반도체트랙', '기계시스템디자인트랙', 'AI로봇융합트랙'],
  산업시스템공학부: ['산업공학트랙', '응용산업데이터공학트랙'],
  창의융합대학: ['AI응용학과', '융합보안학과', '미래모빌리티학과'],
  ICT디자인학부: ['영상·애니메이션디자인트랙', '게임그래픽디자인트랙'],
  글로벌인재대학: ['SW융합학과'],
}

export const TRACK_GROUPS = Object.entries(GROUPS)
  .map(([name, tracks]) => ({ name, tracks: tracks.map((t) => ({ name: t })).sort(byName) }))
  .sort(byName)

// 제목에 쓰는 짧은 이름: '빅데이터트랙' → '빅데이터', 'AI응용학과' → 'AI응용'
export const shortTrack = (name) => name.replace(/(트랙|학과)$/, '')
