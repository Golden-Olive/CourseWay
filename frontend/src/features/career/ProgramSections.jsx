import { useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { toAreas, toProgramPlan, typeFilters } from './programs.js'
import { KindFilter, SectionHead, TipBox, useDraw, useTip } from './sectionParts.jsx'
import currentBadge from './currentSemester.svg'

// 비교과 로드맵: 들은 비교과를 학기마다 놓는다. 틀은 교과 로드맵과 같다(1행 8열, 학년 사이 구분선)
//   state: 자료 상태 { status, data } (useResources의 'extra:직업이름'), current: 현재 학기 '3-1', guest: 비로그인
export function ProgramRoadmap({ state, current, guest, onRetry }) {
  const { semesters, unplaced } = useMemo(() => toProgramPlan(state?.data ?? {}), [state?.data])
  const all = semesters.flatMap((s) => s.programs)
  const message = guest ? '로그인하면 학기마다 들은 비교과를 볼 수 있어요' : !all.length && !unplaced ? '아직 이수한 비교과가 없어요' : null
  return (
    <ProgramSection id="pr-title" title="비교과 로드맵" programs={all} state={guest ? { status: 'ready' } : state} message={message} onRetry={onRetry}>
      {(cell) => (
        <>
          {[0, 2, 4, 6].map((y) => (
            <div key={y} className="cr-year">
              {semesters.slice(y, y + 2).map((s) => (
                <section key={s.label} aria-label={`${s.label} 학기 비교과`}>
                  <h3>
                    {s.label}
                    {s.label === current && <img src={currentBadge} alt="현학기" />}
                  </h3>
                  <ul>{s.programs.map((p, i) => cell(p, i))}</ul>
                </section>
              ))}
            </div>
          ))}
          {unplaced > 0 && <p className="cr-note">학기를 알 수 없는 비교과 {unplaced}개는 표시하지 않았어요</p>}
        </>
      )}
    </ProgramSection>
  )
}

// 추천 비교과: 분야(직업공통능력)마다 칼럼 하나. 누르면 신청 페이지가 새 탭으로 열린다
export function ProgramPicks({ state, onRetry }) {
  const areas = toAreas(state?.data ?? {}) // 화면을 다시 그릴 때마다 지금 시각으로 마감을 가린다
  const message = !areas.length ? '이 직업에 추천할 비교과가 아직 없어요' : areas.some((a) => a.programs.length) ? null : '지금 신청할 수 있는 추천 비교과가 없어요'
  return (
    <ProgramSection id="pp-title" title="추천 비교과" programs={areas.flatMap((a) => a.programs)} state={state} message={message} columns={areas.length} onRetry={onRetry}>
      {(cell) =>
        areas.map((a) => (
          <section key={a.id} className="cr-area" aria-label={a.name}>
            <h3>
              {a.name}
              <span>{a.programs.length}개</span>
            </h3>
            {a.programs.length ? <ul>{a.programs.map((p, i) => cell(p, i, true))}</ul> : <p className="cr-none">지금 신청할 수 있는 비교과가 없어요</p>}
          </section>
        ))
      }
    </ProgramSection>
  )
}

// 두 섹션의 공통 틀: 제목, 비교과 유형 보기, 큰 상자, 설명. children(cell): 칸을 그리는 함수를 받아 상자 안을 그린다
function ProgramSection({ id, title, programs, state, message, columns, onRetry, children }) {
  const [focus, setFocus] = useState(null)
  const [tip, tipProps] = useTip()
  const root = useDraw()
  const ready = state?.status === 'ready' && !message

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

  return (
    <section ref={root} className="course-map" aria-labelledby={id}>
      <SectionHead id={id} title={title} filter={ready && <KindFilter label="비교과 유형" items={typeFilters(programs)} focus={focus} onFocus={setFocus} />} />
      {ready ? (
        <div className={`cr-box${focus ? ' focusing' : ''}`} style={columns && { gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
          {children(cell)}
        </div>
      ) : (
        <div className="cr-box cr-empty" role="status">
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
      )}
      {tip && createPortal(<ProgramTip program={tip.item} at={tip.at} />, document.body)}
    </section>
  )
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
