// 상상로드 시작 첫 화면: 직업으로 시작할지, 트랙으로 시작할지 고른다
export default function EntryStep({ onJob, onTrack }) {
  return (
    <div className="entry">
      <h2 id="modal-title">무엇으로 진로 로드맵을 만들까요?</h2>
      <div className="entry-list">
        <button className="entry-card main" onClick={onJob}>
          <b>희망 직업 선택</b>
          <span>목표 직무에 맞는 최적의 트랙 조합 추천</span>
          <em>추천</em>
        </button>
        <button className="entry-card" onClick={onTrack}>
          <b>전공·트랙 선택</b>
          <span>이미 관심 있는 트랙으로 커리큘럼 탐색</span>
        </button>
      </div>
    </div>
  )
}
