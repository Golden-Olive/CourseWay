import { useEffect, useRef } from 'react'

// 단계가 바뀌어도 크기·모서리·그림자가 그대로인 공통 모달 프레임 (964×639, 1440px 화면 기준).
//   안쪽 화면만 갈아 끼우면 프레임은 다시 그려지지 않는다. 제목(h2)에는 id="modal-title"을 붙인다.
//   compact: 상상로드 시작 첫 화면에만 쓰는 작은 크기(760×266). 크기가 바뀔 때는 프레임을 새로 띄운다(진입 모션)
//   late: 뒤 화면이 먼저 보인 뒤에 뜬다
//   onClose: 바깥 클릭·Esc로 닫으려 할 때 부른다. 없으면 닫히지 않는다
export default function ModalContainer({ compact = false, late = false, onClose, children }) {
  const frameRef = useRef(null)
  useEffect(() => frameRef.current?.focus(), [compact])
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose?.()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className={late ? 'overlay dim late' : 'overlay dim'} onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div key={String(compact)} ref={frameRef} className={compact ? 'modal-frame compact' : 'modal-frame'} role="dialog" aria-modal="true" aria-labelledby="modal-title" tabIndex={-1}>
        {children}
      </div>
    </div>
  )
}
