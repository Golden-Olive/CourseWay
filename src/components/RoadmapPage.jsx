// 다음 단계: 직업 선택과 8학기 로드맵 화면이 들어갈 자리
export default function RoadmapPage({ user }) {
  return (
    <main className="roadmap">
      <h1>{user.name}님의 로드맵</h1>
      <p>{user.tracks ? `1트랙 ${user.tracks.first} · 2트랙 ${user.tracks.second}` : user.department}</p>
      <p>로드맵 화면은 준비 중이에요.</p>
    </main>
  )
}
