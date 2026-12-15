// 분야별 일러스트 아이콘 (임시 직접 그린 SVG, 디자인 아이콘이 나오면 교체)
const NAVY = '#2a3350'
const BLUE = '#4a8be0'

const icons = {
  dev: (
    <>
      <rect x="9" y="11" width="46" height="33" rx="5" fill="#e8f0ff" stroke={NAVY} strokeWidth="4" />
      <path d="M26 21l-6 7 6 7M38 21l6 7-6 7" fill="none" stroke={NAVY} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M35 19l-6 18" stroke={BLUE} strokeWidth="3.5" strokeLinecap="round" />
      <path d="M32 44v8" stroke={BLUE} strokeWidth="5" />
      <rect x="20" y="51" width="24" height="5" rx="2.5" fill={NAVY} />
    </>
  ),
  eng: (
    <>
      <g fill="#8a9ab5">
        {[0, 45, 90, 135, 180, 225, 270, 315].map((a) => (
          <rect key={a} x="39" y="6" width="7" height="9" rx="1.5" transform={`rotate(${a} 42.5 22)`} />
        ))}
        <circle cx="42.5" cy="22" r="11" />
      </g>
      <circle cx="42.5" cy="22" r="5" fill="#eaf6f1" />
      <path d="M13 53l17-17" stroke={NAVY} strokeWidth="8" strokeLinecap="round" />
      <circle cx="35" cy="31" r="9" fill={NAVY} />
      <rect x="35" y="22" width="8" height="8" fill="#eaf6f1" transform="rotate(45 39 26)" />
    </>
  ),
  elec: (
    <>
      <circle cx="32" cy="33" r="22" fill="#fdebb5" />
      <path d="M36 8L18 36h12l-4 20 20-30H33z" fill={NAVY} transform="translate(2 2)" />
      <path d="M36 8L18 36h12l-4 20 20-30H33z" fill="#f6c935" />
      <circle cx="49" cy="14" r="2.5" fill="#f6c935" />
      <circle cx="14" cy="50" r="2.5" fill="#f6c935" />
    </>
  ),
  data: (
    <>
      <rect x="8" y="14" width="48" height="38" rx="6" fill="#bfdcf7" />
      <rect x="15" y="36" width="7" height="12" rx="1.5" fill={BLUE} />
      <rect x="27" y="30" width="7" height="18" rx="1.5" fill={BLUE} />
      <rect x="45" y="24" width="8" height="24" rx="1.5" fill={NAVY} />
      <path d="M14 30l12-12 12 8 14-12" fill="none" stroke={NAVY} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="26" cy="18" r="3" fill={NAVY} />
      <circle cx="38" cy="26" r="3" fill="#fff" stroke={NAVY} strokeWidth="2" />
    </>
  ),
  sec: (
    <>
      <path d="M32 7L10 15v15c0 14 9 23 22 28V7z" fill={NAVY} />
      <path d="M32 7l22 8v15c0 14-9 23-22 28V7z" fill={BLUE} />
      <circle cx="32" cy="29" r="6" fill="#fff" />
      <path d="M29 33h6l1.5 13h-9z" fill="#fff" />
    </>
  ),
  design: (
    <>
      <path d="M30 8C15 8 6 19 8 32c2 14 14 24 26 22 6-1 4-7 8-9 4-2 12 2 14-7C58 20 46 8 30 8z" fill="#efdcc0" />
      <circle cx="26" cy="19" r="4" fill="#f78fb3" />
      <circle cx="39" cy="19" r="4" fill="#ffc83d" />
      <circle cx="19" cy="31" r="4" fill={NAVY} />
      <circle cx="21" cy="43" r="4" fill="#fff" />
      <circle cx="43" cy="31" r="4" fill="#d9a35d" />
      <path d="M33 45l22-20" stroke={NAVY} strokeWidth="4" strokeLinecap="round" />
    </>
  ),
}

export default function FieldIcon({ id }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true">
      {icons[id]}
    </svg>
  )
}
