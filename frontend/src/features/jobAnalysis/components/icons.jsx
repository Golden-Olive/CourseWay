// 역량분석 화면 전용 아이콘 (선만 쓰고 색은 currentColor)
export const ChevronIcon = ({ className }) => (
  <svg className={className} viewBox="0 0 6 10" aria-hidden="true">
    <path d="M1 1l4 4-4 4" />
  </svg>
)
export const CloseIcon = () => (
  <svg viewBox="0 0 12 12" aria-hidden="true">
    <path d="M1 1l10 10M11 1L1 11" />
  </svg>
)
