import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import ScoreBar from '../roadmap/components/start/ScoreBar.jsx'
import { ANALYSIS_FAILED } from '../roadmap/api.js'
import { keyStart } from './columns.js'

// 크기는 모두 px(1440 기준)로 적고 rem으로 바꿔 쓴다. career.css의 값과 같아야 한다
const GAP = 28 // 단 사이
const PAD = 24 // 상자 안쪽 좌우
const HEAD = 80 // 머리글 60 + 아래 여백 20
const ROW = 40
const MAX_VISIBLE = 7
const SHUT = 64
const rem = (px) => `${px / 12}rem`
// 접힐 때: 헤더 쪽으로 끌려갔다가 한 번 튕겨 자리 잡는다
const stick = (el) => el.animate([{ transform: 'none' }, { transform: 'translateY(-0.5rem)', offset: 0.55 }, { transform: 'none' }], { duration: 350, easing: 'ease-out' })

// 펼칠 때: 상자 아래쪽만 4px 더 내려갔다가 돌아온다. 더 내려간 만큼 여백을 줄여 아래 로드맵은 밀지 않는다
function drop(el) {
  const [from, to] = [`${el.offsetHeight}px`, el.style.height]
  const frames = [
    { height: from, marginBottom: 0, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
    { height: `calc(${to} + 0.3333rem)`, marginBottom: '-0.3333rem', offset: 0.65, easing: 'ease-in-out' },
    { height: to, marginBottom: 0 },
  ]
  el.animate(frames, { duration: 370 })
}

// 단계형 선택창. 왼쪽 끝은 고정하고, 고를 때마다 오른쪽에 다음 단이 펼쳐진다. 다 고르면 한 줄로 접을 수 있다
//   cols: 보여 줄 단(columns.js), path: 단마다 고른 값, labels: 고른 줄의 글자, done: 끝까지 골랐는가, shut: 접혀 있는가
//   onPick(단 번호, 값): 고르기(고른 것을 다시 누르면 취소), onRetry(자료 이름): 실패한 자료 다시 받기
//   progress: 접었을 때 오른쪽에 놓을 것(ProgressSummary)
export default function CareerPicker({ cols, res, path, labels, done, shut, progress, onPick, onFold, onRetry, onMake }) {
  const box = useRef(null)
  const panel = useRef(null)
  const wasShut = useRef(shut)
  useLayoutEffect(() => {
    if (shut !== wasShut.current && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      ;(shut ? stick : drop)(panel.current)
    }
    wasShut.current = shut
  }, [shut])
  const [lines, setLines] = useState([])
  const at = path.map((_, i) => cols.slice(0, i).reduce((x, c) => x + c.w + GAP, 0))
  const width = cols.reduce((x, c) => x + c.w + GAP, 0) - GAP + PAD * 2
  const full = cols.at(-1).last // 마지막 단은 화면 오른쪽 끝까지 채운다
  const rows = Math.max(...cols.map((c) => (c.reasons && c.rows.length ? MAX_VISIBLE : c.rows.length ? Math.min(c.rows.length, MAX_VISIBLE) : 3)))

  // 고른 줄끼리 잇는 선. 목록을 스크롤해 고른 줄이 안 보이면 목록 끝에 붙인다
  const draw = useCallback(() => {
    const unit = parseFloat(getComputedStyle(document.documentElement).fontSize) / 12
    const ends = [...box.current.querySelectorAll('.cp-col')].map((col) => {
      const on = col.querySelector('.on')
      if (!on) return null
      const list = on.closest('ul')
      const y = on.offsetTop + on.offsetHeight / 2 - list.scrollTop
      const top = list.offsetTop + 18 * unit
      return { x: col.offsetLeft, right: col.offsetLeft + col.offsetWidth, y: Math.min(Math.max(y, top), list.offsetTop + list.clientHeight - 22 * unit) }
    })
    const next = []
    for (let i = 0; ends[i] && ends[i + 1]; i++) next.push(linePath(ends[i], ends[i + 1], 8 * unit))
    setLines((old) => (old.join() === next.join() ? old : next))
  }, [])
  useLayoutEffect(draw)
  useEffect(() => {
    window.addEventListener('resize', draw)
    return () => window.removeEventListener('resize', draw)
  }, [draw])

  const start = keyStart(path)
  // 접혀 있으면 상자 어디를 눌러도 펼친다. 안의 버튼을 눌러도 이 클릭으로 올라오므로 버튼에는 따로 달지 않는다
  return (
    <section ref={panel} onClick={shut ? onFold : undefined} className={`cp${shut ? ' shut' : ''}`} aria-label="로드맵 선택창" style={{ width: full ? '100%' : rem(width), height: rem(shut ? SHUT : HEAD + rows * ROW) }}>
      <div className="cp-cols" ref={box} inert={shut ? '' : undefined}>
        <svg className="cp-lines" aria-hidden="true">
          {lines.slice(0, Math.max(0, path.length - 1)).map((d, i) => (
            <path key={path.slice(0, i + 2).join('>')} d={d} pathLength="1" />
          ))}
        </svg>
        {cols.map((col, i) => (
          <Column
            key={[...path.slice(0, i), col.head].join('>')}
            col={col}
            state={res[col.need]}
            left={cols.slice(0, i).reduce((x, c) => x + c.w + GAP, 0)}
            value={path[i]}
            now={!done && i === cols.length - 1}
            leaf={done && i === cols.length - 1}
            onPick={(id) => onPick(i, id)}
            onScroll={draw}
            onRetry={() => onRetry(col.need)}
            onMake={onMake}
          />
        ))}
      </div>
      {done && (
        <div className="cp-line" inert={shut ? undefined : ''}>
          <div className="cp-path">
            {at.map((_, i) => (
              <span key={i} className={i < start ? '' : 'key'}>
                {i === start ? <i className="bar" /> : i > 0 && <Chevron />}
                <button type="button" title="눌러서 선택 변경">
                  {labels[i]}
                </button>
              </span>
            ))}
          </div>
          {progress}
        </div>
      )}
      {done && (
        <button type="button" className="cp-toggle" aria-expanded={!shut} onClick={shut ? undefined : onFold}>
          {shut ? '펼치기' : '접기'}
          <svg viewBox="0 0 12 12" aria-hidden="true">
            <path d="M2 8l4-4 4 4" />
          </svg>
        </button>
      )}
    </section>
  )
}

const Chevron = () => (
  <svg viewBox="0 0 6 10" aria-hidden="true">
    <path d="M1 1l4 4-4 4" />
  </svg>
)

// 왼쪽 줄의 오른쪽 끝에서 다음 단 줄의 왼쪽 끝까지. 높이가 다르면 가운데에서 둥글게 꺾는다
function linePath(a, b, radius) {
  const dy = b.y - a.y
  if (Math.abs(dy) < 1) return `M${a.right} ${a.y}H${b.x}`
  const mid = (a.right + b.x) / 2
  const r = Math.min(radius, Math.abs(dy) / 2)
  const s = Math.sign(dy)
  return `M${a.right} ${a.y}H${mid - r}Q${mid} ${a.y} ${mid} ${a.y + s * r}V${b.y - s * r}Q${mid} ${b.y} ${mid + r} ${b.y}H${b.x}`
}

function Column({ col, state, left, value, now, leaf, onPick, onScroll, onRetry, onMake }) {
  const list = useRef(null)
  const [more, setMore] = useState(false) // 아래에 줄이 더 있는가
  const [peek, setPeek] = useState(null) // 마우스를 올린 줄. 추천 이유를 보여 준다
  const size = col.rows.length
  const check = () => {
    const ul = list.current
    setMore(!!ul && ul.scrollTop + ul.clientHeight < ul.scrollHeight - 4)
  }
  // 고른 줄이 목록 밖에 있으면 가운데로 오게 스크롤한다
  useLayoutEffect(() => {
    const ul = list.current
    const on = ul?.querySelector('.on')
    if (on) {
      const top = on.offsetTop - ul.offsetTop
      if (top < ul.scrollTop || top + on.offsetHeight > ul.scrollTop + ul.clientHeight) ul.scrollTop = top - ul.clientHeight / 2 + on.offsetHeight / 2
    }
    check()
  }, [value, size])

  const picks = col.rows.filter((r) => r.id)
  const reason = (picks.find((r) => r.id === peek) ?? picks.find((r) => r.id === value) ?? picks[0])?.reason
  const waiting = !!col.need && (!state || state.status === 'loading')
  return (
    <div className={`cp-col${col.last ? ' last' : ''}${col.reasons ? ' reasons' : ''}${now ? ' now' : ''}${more ? ' more' : ''}`} style={{ left: rem(left), ...(col.last ? { right: 0 } : { width: rem(col.w) }) }}>
      <h2>
        {col.head}
        {size > 0 && (col.bars ? <span className="cp-score-head">적합도</span> : <span>{col.note}</span>)}
      </h2>
      {size > 0 ? (
        <>
          <ul
            ref={list}
            onScroll={() => {
              check()
              onScroll()
            }}
            onMouseLeave={() => setPeek(null)}
          >
            {col.rows.map((r) =>
              r.sub ? (
                <li key={r.sub} className="sub">
                  {r.sub}
                </li>
              ) : (
                <li key={r.id}>
                  <button
                    type="button"
                    className={r.id === value ? (leaf ? 'on leaf' : 'on') : ''}
                    aria-pressed={r.id === value}
                    title={r.id === value ? '다시 누르면 선택이 취소돼요' : undefined}
                    onClick={() => onPick(r.id)}
                    onMouseEnter={() => setPeek(r.id)}
                    onFocus={() => setPeek(r.id)}
                    onBlur={() => setPeek(null)}
                  >
                    <b>{r.label}</b>
                    <svg viewBox="0 0 10 10" aria-hidden="true">
                      <path d="M2 2l6 6M8 2l-6 6" />
                    </svg>
                    {col.bars ? r.score !== undefined && <ScoreBar score={r.score} hideLabel /> : r.note && <span>{r.note}</span>}
                  </button>
                </li>
              ),
            )}
          </ul>
          {reason && <p className="cp-why">{reason}</p>}
        </>
      ) : waiting ? (
        <p className="cp-none" role="status">
          {state?.analyzing ? '이 직업을 처음 분석하고 있어요. 1분쯤 걸릴 수 있어요.' : col.reasons ? '추천을 찾고 있어요…' : '불러오는 중…'}
        </p>
      ) : state?.status === 'failed' ? (
        <div className="cp-none" role="alert">
          {state.error.status === ANALYSIS_FAILED ? '이 직업을 분석하지 못했어요' : '불러오지 못했어요'}
          <button type="button" onClick={onRetry}>
            다시 시도
          </button>
        </div>
      ) : (
        <div className="cp-none">
          {col.empty}
          {col.canMake && (
            <button type="button" onClick={onMake}>
              로드맵 만들기
            </button>
          )}
        </div>
      )}
    </div>
  )
}
