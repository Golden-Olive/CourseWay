import { useEffect, useRef, useState } from 'react'

// 하위 메뉴가 있는 헤더 메뉴. 마우스를 올리면 펼쳐지고, 벗어나기·바깥 누르기·Esc로 닫힌다
// onClick: 메뉴 이름을 눌렀을 때 갈 곳
// items: [{ label, on(지금 보는 화면인지), onClick }]
export default function NavGroup({ label, onClick, items }) {
  const [open, setOpen] = useState(false)
  const box = useRef(null)

  useEffect(() => {
    if (!open) return
    const onDown = (e) => {
      if (!box.current?.contains(e.target)) setOpen(false)
    }
    const onKey = (e) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <div
      className="nav-group"
      ref={box}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onBlur={(e) => {
        // Tab으로 메뉴 밖으로 나가면 닫는다
        if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false)
      }}
    >
      <button
        className={items.some((i) => i.on) ? 'on' : ''}
        aria-expanded={open}
        onClick={() => {
          setOpen(false)
          onClick()
        }}
      >
        {label}
      </button>
      {open && (
        <div className="nav-sub">
          <ul>
            {items.map((i) => (
              <li key={i.label}>
                <button
                  className={i.on ? 'on' : ''}
                  aria-current={i.on ? 'page' : undefined}
                  onClick={() => {
                    setOpen(false)
                    i.onClick()
                  }}
                >
                  {i.label}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
