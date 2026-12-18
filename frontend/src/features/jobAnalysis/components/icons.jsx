// 직무분석 화면 전용 아이콘 (선만 쓰고 색은 currentColor)
const Svg = ({ children, className }) => (
  <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
    {children}
  </svg>
)

export const TargetIcon = (p) => (
  <Svg {...p}>
    <circle cx="12" cy="12" r="9" />
    <circle cx="12" cy="12" r="5" />
    <circle cx="12" cy="12" r="1.2" />
  </Svg>
)
export const TrendIcon = (p) => (
  <Svg {...p}>
    <path d="M3 17l6-6 4 4 8-8" />
    <path d="M15 7h6v6" />
  </Svg>
)
export const WarnIcon = (p) => (
  <Svg {...p}>
    <path d="M12 3.5l9.5 16.5h-19z" />
    <path d="M12 10v4.5M12 17.2v.3" />
  </Svg>
)
export const CheckIcon = (p) => (
  <Svg {...p}>
    <path d="M4 12.5l5 5L20 6.5" />
  </Svg>
)
export const LayersIcon = (p) => (
  <Svg {...p}>
    <path d="M12 4l9 5-9 5-9-5z" />
    <path d="M3 14l9 5 9-5" />
  </Svg>
)
export const BuildingIcon = (p) => (
  <Svg {...p}>
    <path d="M5 20V5.5L13 4v16M13 9l6 1.5V20M3.5 20h17" />
    <path d="M8 8h2M8 11h2M8 14h2M16 13h1M16 16h1" />
  </Svg>
)
export const SortIcon = (p) => (
  <Svg {...p}>
    <path d="M8 4v16M4.5 7.5L8 4l3.5 3.5M16 20V4M12.5 16.5L16 20l3.5-3.5" />
  </Svg>
)
export const ChevronIcon = (p) => (
  <Svg {...p}>
    <path d="M9 5l7 7-7 7" />
  </Svg>
)
export const CursorIcon = (p) => (
  <Svg {...p}>
    <path d="M6 4l12 6-5.5 1.5L11 17z" />
  </Svg>
)
export const AwardIcon = (p) => (
  <Svg {...p}>
    <circle cx="12" cy="9" r="5" />
    <path d="M9 13.5L8 20l4-2 4 2-1-6.5" />
  </Svg>
)
