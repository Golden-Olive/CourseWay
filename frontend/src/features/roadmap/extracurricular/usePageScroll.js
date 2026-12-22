import { useEffect } from 'react'

const LOCK_MS = 850 // 한 번 넘어가는 동안(부드러운 이동이 끝날 때까지) 다음 입력을 받지 않는다

// 휠이나 방향키를 한 번 움직이면 한 화면씩 부드럽게 넘어간다 (사용법 페이지의 GuidePage와 같은 방식).
//   el: 스크롤하는 요소(.rm-left), 그 안의 .rm-sempage(학기 로드맵)와 .ec(나의 비교과)가 한 화면씩이다.
//   학기 카드의 과목 목록(.sem ul)과 프로그램 목록(.ec-list) 위에서는 목록이 스크롤할 수 있는 동안 목록이 먼저 움직인다.
//   목록이 끝에 닿아도 이어서 굴리는 동안은 넘어가지 않고, 잠깐 멈췄다가 다시 굴리면 넘어간다.
export default function usePageScroll(ref, enabled) {
  useEffect(() => {
    const el = ref.current
    if (!el || !enabled) return
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    let busy = false
    let lock = 0
    let timer
    const targets = () => {
      const max = el.scrollHeight - el.clientHeight
      return [...el.querySelectorAll('.rm-sempage, .ec')].map((p) => Math.min(Math.round(p.offsetTop), max))
    }
    const go = (dir) => {
      const t = targets()
      if (t.length < 2) return
      let i = 0
      t.forEach((y, k) => {
        if (Math.abs(y - el.scrollTop) < Math.abs(t[i] - el.scrollTop)) i = k
      })
      const n = Math.max(0, Math.min(t.length - 1, i + dir))
      if (n === i && Math.abs(t[i] - el.scrollTop) < 4) return
      busy = true
      el.scrollTo({ top: t[n], behavior: still ? 'auto' : 'smooth' })
      timer = setTimeout(() => (busy = false), still ? 0 : LOCK_MS)
    }
    const onWheel = (e) => {
      if (e.ctrlKey) return
      const inner = e.target.closest?.('.sem ul, .ec-list')
      if (inner) {
        const room = e.deltaY > 0 ? inner.scrollTop + inner.clientHeight < inner.scrollHeight - 1 : inner.scrollTop > 0
        if (room) {
          lock = Date.now() + 200
          return // 목록이 먼저 스크롤된다
        }
      }
      e.preventDefault()
      const now = Date.now()
      if (busy || now < lock) {
        lock = now + 200 // 트랙패드의 남은 관성은 무시
        return
      }
      if (Math.abs(e.deltaY) < 6) return
      lock = now + 200
      go(e.deltaY > 0 ? 1 : -1)
    }
    const onKey = (e) => {
      if (e.ctrlKey || e.altKey || e.metaKey || e.defaultPrevented) return
      if (e.target.closest?.('button, a, input, textarea, select, [role="dialog"]')) return
      const down = ['ArrowDown', 'PageDown', ' '].includes(e.key)
      const up = ['ArrowUp', 'PageUp'].includes(e.key)
      if (!down && !up) return
      e.preventDefault()
      if (!busy) go(down ? 1 : -1)
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    addEventListener('keydown', onKey)
    return () => {
      el.removeEventListener('wheel', onWheel)
      removeEventListener('keydown', onKey)
      clearTimeout(timer)
    }
  }, [ref, enabled])
}
