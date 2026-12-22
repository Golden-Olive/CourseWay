// 오른쪽 위 '돌아가기' 버튼 (왼쪽 화살표 + 글자)
export default function BackButton({ label, onClick }) {
  return (
    <button type="button" className="match-back" onClick={onClick}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M19 12H5M11 6l-6 6 6 6" />
      </svg>
      {label}
    </button>
  )
}
