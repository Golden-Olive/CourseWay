import { useEffect, useRef, useState } from 'react'
import { typeInfo } from './programTypes.js'

const FEW = 3 // 프로그램이 이만큼 이하면 아래에 점선 안내 칸을 둔다

// 직업공통능력 하나의 칸: 제목, 밑줄, 프로그램 목록(칸 높이는 고정, 넘치면 칸 안에서 스크롤)
//   focusType: 범례에서 고른 유형(그 유형 줄만 또렷하게)
export default function AbilityColumn({ ability, flash, focusType, onEnter, onLeave }) {
  const list = useRef(null)
  const [more, setMore] = useState(false) // 아래에 더 있으면 흐림
  const n = ability.programs.length

  useEffect(() => {
    const el = list.current
    if (!el) return
    const check = () => setMore(el.scrollHeight - el.scrollTop - el.clientHeight > 2)
    check()
    el.addEventListener('scroll', check, { passive: true })
    const ro = new ResizeObserver(check)
    ro.observe(el)
    return () => {
      el.removeEventListener('scroll', check)
      ro.disconnect()
    }
  }, [n])

  return (
    <section className={`ec-col${flash ? ' flash' : ''}`} data-ability={ability.id}>
      <header>
        <h3>{ability.name}</h3>
        <span className="ec-count">{n}개</span>
      </header>
      {n === 0 ? (
        <div className="ec-empty">
          <b>–</b>
          <p>참여할 수 있는 비교과가 아직 없어요</p>
          <small>새 프로그램이 열리면 여기에 보여요</small>
        </div>
      ) : (
        <div className={`ec-listwrap${more ? ' more' : ''}`}>
          <ul ref={list} className="ec-list">
            {ability.programs.map((p) => {
              const t = typeInfo(p.type)
              return (
                <li
                  key={p.id}
                  className={`ec-row ${t.key}${p.done ? ' done' : ''}${focusType && p.type === focusType ? ' hit' : ''}`}
                  tabIndex={0}
                  onMouseEnter={(e) => onEnter(p, e.currentTarget)}
                  onMouseLeave={onLeave}
                  onFocus={(e) => onEnter(p, e.currentTarget)}
                  onBlur={onLeave}
                >
                  <span className="ec-name">{p.title}</span>
                  {p.done ? (
                    <svg className="ec-check" viewBox="0 0 20 20" role="img" aria-label="이수 완료">
                      <circle cx="10" cy="10" r="10" />
                      <path d="m5.8 10.4 2.9 2.9 5.5-6" />
                    </svg>
                  ) : (
                    <span className="ec-pt">+{p.point}</span>
                  )}
                </li>
              )
            })}
            {n <= FEW && <li className="ec-hint">새 프로그램이 열리면 여기에 보여요</li>}
          </ul>
        </div>
      )}
    </section>
  )
}
