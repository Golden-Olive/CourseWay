import { useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { toAreas, toProgramPlan, typeFilters } from './programs.js'
import { KindFilter, SectionHead, TipBox, useDraw, useTip } from './sectionParts.jsx'

// 이수한 비교과: 진로로드맵 상자의 아래쪽. 바로 위 과목과 같은 학기 열에, 그 학기에 이수한 비교과를 놓는다
//   state: 자료 상태 { status, data } (useResources의 'extra:직업이름'), guest: 비로그인
//   current: 현재 학기 '3-1'(모두 이수했으면 null). 이 학기까지만 '이수 내역 없음'을 쓰고, 아직 오지 않은 학기는 비워 둔다
export function TakenPrograms({ state, current, guest, onRetry }) {
  const { semesters, unplaced } = useMemo(() => toProgramPlan(state?.data ?? {}), [state?.data])
  const [focus, setFocus] = useState(null)
  const [cell, tip] = useProgramCells(focus)
  const all = semesters.flatMap((s) => s.programs)
  const message = guest ? '로그인하면 학기마다 이수한 비교과를 볼 수 있어요' : !all.length && !unplaced ? '아직 이수한 비교과가 없어요' : null
  const ready = state?.status === 'ready' && !message
  return (
    <section className="cr-taken" aria-labelledby="pr-title">
      <div className="cr-taken-head">
        <h3 id="pr-title">이수 비교과</h3>
        {ready && <KindFilter label="유형" items={typeFilters(all)} focus={focus} onFocus={setFocus} />}
      </div>
      {ready ? (
        <div className={`cr-grid${focus ? ' focusing' : ''}`}>
          {[0, 2, 4, 6].map((y) => (
            <div key={y} className="cr-year">
              {semesters.slice(y, y + 2).map((s) => (
                <section key={s.label} aria-label={`${s.label} 학기에 이수한 비교과`}>
                  <ul>
                    {s.programs.map((p, i) => cell(p, i))}
                    {!s.programs.length && (!current || s.label <= current) && (
                      <li className="none">
                        <div>이수 내역 없음</div>
                      </li>
                    )}
                  </ul>
                </section>
              ))}
            </div>
          ))}
          {unplaced > 0 && <p className="cr-note">학기를 알 수 없는 비교과 {unplaced}개는 표시하지 않았어요</p>}
        </div>
      ) : (
        <ProgramState state={guest ? { status: 'ready' } : state} message={message} onRetry={onRetry} />
      )}
      {tip}
    </section>
  )
}

// 추천 비교과: 분야(직업공통능력)마다 칼럼 하나. 누르면 신청 페이지가 새 탭으로 열린다
export function ProgramPicks({ state, onRetry }) {
  const areas = toAreas(state?.data ?? {}) // 화면을 다시 그릴 때마다 지금 시각으로 마감을 가린다
  const all = areas.flatMap((a) => a.programs)
  const message = !areas.length ? '이 직업에 추천할 비교과가 아직 없어요' : all.length ? null : '지금 신청할 수 있는 추천 비교과가 없어요'
  const [focus, setFocus] = useState(null)
  const [cell, tip] = useProgramCells(focus)
  const root = useDraw()
  const ready = state?.status === 'ready' && !message
  return (
    <section ref={root} className="course-map" aria-labelledby="pp-title">
      <SectionHead id="pp-title" title="추천 비교과" filter={ready && <KindFilter label="비교과 유형" items={typeFilters(all)} focus={focus} onFocus={setFocus} />} />
      {ready ? (
        <div className={`cr-box cr-grid${focus ? ' focusing' : ''}`} style={{ gridTemplateColumns: `repeat(${areas.length}, minmax(0, 1fr))` }}>
          {areas.map((a) => (
            <section key={a.id} className="cr-area" aria-label={a.name}>
              <h3>
                {a.name}
                <span>{a.programs.length}개</span>
              </h3>
              {a.programs.length ? <ul>{a.programs.map((p, i) => cell(p, i, true))}</ul> : <p className="cr-none">지금 신청할 수 있는 비교과가 없어요</p>}
            </section>
          ))}
        </div>
      ) : (
        <div className="cr-box">
          <ProgramState state={state} message={message} onRetry={onRetry} />
        </div>
      )}
      {tip}
    </section>
  )
}

// 비교과를 보여 줄 수 없을 때의 안내: 실패, 빈 결과(message), 불러오는 중
function ProgramState({ state, message, onRetry }) {
  return (
    <div className="cr-empty" role="status">
      {state?.status === 'failed' ? (
        <>
          비교과를 불러오지 못했어요
          <button type="button" onClick={onRetry}>
            다시 시도하기
          </button>
        </>
      ) : state?.status === 'ready' ? (
        message
      ) : (
        '비교과를 불러오고 있어요. 처음 고른 직업은 시간이 더 걸릴 수 있어요.'
      )}
    </div>
  )
}

// 비교과 칸과 설명 상자. 돌려주는 값: [칸을 그리는 함수(비교과, 순서, 추천인가), 떠 있는 설명]
function useProgramCells(focus) {
  const [tip, tipProps] = useTip()
  const cell = (p, i, pick) => {
    const inner = (
      <>
        <span>{p.name}</span>
        {pick && <em>+{p.point}</em>}
      </>
    )
    return (
      <li key={`${p.id}-${i}`} className={`program${p.kind ? ` k-${p.kind}` : ''}${focus && p.kind === focus ? ' hit' : ''}`}>
        {pick && p.url ? (
          <a href={p.url} target="_blank" rel="noopener noreferrer" {...tipProps(p)}>
            {inner}
          </a>
        ) : (
          <div tabIndex={0} {...tipProps(p)}>
            {inner}
          </div>
        )}
      </li>
    )
  }
  return [cell, tip && createPortal(<ProgramTip program={tip.item} at={tip.at} />, document.body)]
}

function ProgramTip({ program: p, at }) {
  const facts = [p.type && { text: p.type, kind: p.kind }, { text: `${p.point}점` }].filter(Boolean)
  return (
    <TipBox at={at} title={p.name} facts={facts} text={p.summary}>
      {(p.apply || p.run) && (
        <dl>
          {p.apply && (
            <>
              <dt>신청</dt>
              <dd>{p.apply}</dd>
            </>
          )}
          {p.run && (
            <>
              <dt>운영</dt>
              <dd>{p.run}</dd>
            </>
          )}
        </dl>
      )}
      {p.url && (
        <strong>
          신청하러 가기
          <svg viewBox="0 0 8 8" aria-hidden="true">
            <path d="M1 7l6-6M2.2 1H7v4.8" />
          </svg>
        </strong>
      )}
    </TipBox>
  )
}
