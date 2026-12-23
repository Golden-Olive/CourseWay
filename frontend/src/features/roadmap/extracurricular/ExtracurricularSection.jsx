import { useCallback, useEffect, useRef, useState } from 'react'
import AbilityColumn from './AbilityColumn.jsx'
import ProgramTooltip from './ProgramTooltip.jsx'
import SavePdfButton from '../components/SavePdfButton.jsx'

const CLOSE_DELAY = 160 // 줄에서 말풍선으로 마우스를 옮기는 동안 닫히지 않게 하는 시간(ms)
const SWITCH_DELAY = 160 // 말풍선이 떠 있을 때 다른 줄로 바꾸기 전에 기다리는 시간(ms). 대각선으로 지나가다 바뀌는 것을 막는다

// 학기 카드 아래 '나의 비교과' 영역. 직업공통능력마다 칸 하나(최대 4열, 넘으면 다음 줄).
//   abilities: [{ id, name, programs }], status: 'loading' | 'failed' | 'ready'
//   flashId: 사이드바에서 고른 능력(잠깐 강조)
//   focusType: 범례에서 고른 프로그램 유형(그 유형만 또렷하게), onToTop: '↑ 학기별 로드맵', onSavePdf: 'PDF로 저장'
export default function ExtracurricularSection({ abilities, status, flashId, focusType, onToTop, onSavePdf }) {
  const root = useRef(null)
  const timer = useRef(null)
  const pending = useRef(null) // 다른 줄로 말풍선을 바꾸려는 대기 중인 타이머
  const overTip = useRef(false) // 마우스가 말풍선 위에 있는 동안은 아래 줄의 호버를 무시한다
  const tipRef = useRef(null)
  const [tip, setTipState] = useState(null) // { program, anchor }
  const setTip = useCallback((v) => {
    tipRef.current = v
    if (!v) overTip.current = false
    setTipState(v)
  }, [])
  const [limitRight, setLimitRight] = useState(window.innerWidth)

  const close = useCallback(() => {
    clearTimeout(pending.current)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setTip(null), CLOSE_DELAY)
  }, [setTip])
  // 말풍선 위: 열려 있는 동안 닫지도 바꾸지도 않는다
  const enterTip = useCallback(() => {
    overTip.current = true
    clearTimeout(pending.current)
    clearTimeout(timer.current)
  }, [])
  const leaveTip = useCallback(() => {
    overTip.current = false
    close()
  }, [close])
  const open = useCallback((program, el) => {
    if (overTip.current) return // 말풍선으로 가는 길에 아래 줄이 닿아도 무시
    clearTimeout(timer.current)
    clearTimeout(pending.current)
    const show = () => {
      const scroller = root.current?.closest('.rm-left')
      setLimitRight(scroller ? scroller.getBoundingClientRect().right : window.innerWidth)
      setTip({ program, anchor: el.getBoundingClientRect() })
    }
    // 이미 다른 줄의 말풍선이 떠 있으면 잠깐 기다렸다가 바꾼다(처음 띄울 때와 같은 줄은 바로)
    if (tipRef.current && tipRef.current.program.id !== program.id) pending.current = setTimeout(show, SWITCH_DELAY)
    else show()
  }, [setTip])

  // 스크롤하거나 창 크기가 바뀌면 말풍선을 닫는다(말풍선 안 스크롤은 제외)
  useEffect(() => {
    if (!tip) return
    const hide = (e) => {
      if (e?.target?.closest?.('.ec-tip')) return
      clearTimeout(timer.current)
      clearTimeout(pending.current)
      setTip(null)
    }
    document.addEventListener('scroll', hide, true)
    window.addEventListener('resize', hide)
    return () => {
      document.removeEventListener('scroll', hide, true)
      window.removeEventListener('resize', hide)
    }
  }, [tip, setTip])
  useEffect(() => () => {
    clearTimeout(timer.current)
    clearTimeout(pending.current)
  }, [])

  const n = abilities.length
  const cols = Math.min(Math.max(n, 1), 4)
  const rows = Math.max(Math.ceil(n / cols), 1)

  return (
    <div className="ec" ref={root} data-ec>
      <div className="ec-head">
        <h2>나의 비교과</h2>
        <SavePdfButton onClick={onSavePdf} disabled={status !== 'ready' || n === 0} />
        <button type="button" className="ec-top" onClick={onToTop}>↑ 학기별 로드맵</button>
      </div>
      {status !== 'ready' || n === 0 ? (
        <p className="ec-status" role="status">
          {status === 'loading' ? '비교과를 불러오고 있어요' : status === 'failed' ? '비교과를 불러오지 못했어요. 서버가 켜져 있는지 확인한 뒤 새로 고쳐 주세요.' : '이 직업과 연결된 비교과 능력이 아직 없어요'}
        </p>
      ) : (
        <div className={`ec-grid${focusType ? ' focusing' : ''}`} style={{ '--cols': cols, '--rows': rows }}>
          {abilities.map((a) => (
            <AbilityColumn key={a.id} ability={a} flash={flashId === a.id} focusType={focusType} onEnter={open} onLeave={close} />
          ))}
        </div>
      )}
      {tip && <ProgramTooltip program={tip.program} anchor={tip.anchor} limitRight={limitRight} onEnter={enterTip} onLeave={leaveTip} />}
    </div>
  )
}
