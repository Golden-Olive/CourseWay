// 제목 옆 'PDF로 저장' 버튼. 학기별 로드맵·나의 비교과·직무분석 머리글에서 같이 쓰고, 각각 그 화면을 저장한다
export default function SavePdfButton({ onClick, disabled, label = 'PDF로 저장' }) {
  return (
    <button type="button" className="hd-btn save-img" onClick={onClick} disabled={disabled}>
      <svg viewBox="0 5.25 16 16" aria-hidden="true">
        <path d="M8 8v8m0 0-3.5-3.5M8 16l3.5-3.5M3 18.5h10" />
      </svg>
      <span>{label}</span>
    </button>
  )
}
