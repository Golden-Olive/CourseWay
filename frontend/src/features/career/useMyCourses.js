import { useCallback, useEffect, useRef, useState } from 'react'
import { getMyCourses, putMyCourses } from './myRoadmaps.js'

// 로드맵(hash)에서 고른 과목. 열 때마다 서버에서 받고, 바꾸면 화면에 먼저 반영한 뒤 저장한다
//   codes: 학수번호 배열 | null(전체 선택), status: 'loading' | 'ready' | 'failed'(받지 못함), saveFailed: 마지막 저장이 실패해 되돌렸는가
//   hash가 없으면(비로그인) null을 돌려준다
export default function useMyCourses(hash) {
  const [state, setState] = useState(null)
  const box = useRef(null) // 지금 로드맵의 { hash, codes: 화면 값, saved: 서버 값, busy: 저장 중 }

  useEffect(() => {
    if (!hash) return
    const mine = { hash, codes: null, saved: null, busy: false }
    box.current = mine
    const show = (patch) => box.current === mine && setState({ hash, codes: mine.codes, ...patch })
    show({ status: 'loading' })
    getMyCourses(hash)
      .then((r) => {
        mine.codes = mine.saved = r.courses && r.courses.map((c) => c.code)
        show({ status: 'ready' })
      })
      .catch((e) => {
        console.info('[api] 고른 과목을 불러오지 못함:', e.message)
        show({ status: 'failed' })
      })
    return () => {
      box.current = null
    }
  }, [hash])

  const change = useCallback(async (codes) => {
    const mine = box.current
    const show = (patch) => box.current === mine && setState({ hash: mine.hash, codes: mine.codes, status: 'ready', ...patch })
    mine.codes = codes
    show()
    if (mine.busy) return // 저장 중이면 끝난 뒤 마지막 값만 이어서 저장한다
    mine.busy = true
    try {
      while (mine.codes !== mine.saved) {
        const next = mine.codes
        await putMyCourses(mine.hash, next)
        mine.saved = next
      }
    } catch (e) {
      console.info('[api] 고른 과목을 저장하지 못함:', e.message)
      mine.codes = mine.saved
      show({ saveFailed: true })
    }
    mine.busy = false
  }, [])

  return hash && state?.hash === hash ? { ...state, change } : null
}
