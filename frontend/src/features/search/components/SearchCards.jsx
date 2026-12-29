// 검색 답변 아래 카드 (화면용 카드 형태는 searchAdapter.js 참고)
//   onRoadmap(job): '진로로드맵에서 전체 보기' (job이 있으면 그 직업을 고른 상태로 연다)
//   onBuilt(): 만드는 중 카드가 로드맵을 다 만들었을 때. 답을 바꿨으면 true
import { useEffect, useRef, useState } from 'react'
import { ANALYSIS_FAILED, getJobSets, getRoadmap } from '../../roadmap/api.js'
import './searchCards.css'

// 카드 틀: 진로로드맵과 같은 제목 줄과 상자(career.css의 .cr-head, .cr-box)를 쓴다. sub는 제목 옆 회색 글자
function CardFrame({ card, onRoadmap, children }) {
  return (
    <section className="s-card">
      <div className="cr-head">
        <h2>{card.title}</h2>
        {card.sub && <small>{card.sub}</small>}
        {card.link && (
          <button type="button" onClick={() => onRoadmap(card.job)}>
            {card.link}
            <svg viewBox="0 0 6 10" aria-hidden="true"><path d="M1 1l4 4-4 4" /></svg>
          </button>
        )}
      </div>
      {children}
    </section>
  )
}

// 칸 하나. tag(이수구분, 기여도 등)는 오른쪽에 회색으로 쓴다
const Cell = ({ name, tag }) => (
  <li className="program">
    <div>
      <span>{name}</span>
      {tag && <em>{tag}</em>}
    </div>
  </li>
)
const cells = (courses) => courses.map((c, i) => <Cell key={`${c.name}-${i}`} {...c} />)

// 학기: 진로로드맵처럼 같은 학년끼리 붙이고, 한 줄에 두 학년씩 놓는다
function Terms({ terms }) {
  const years = terms.reduce((acc, s) => {
    const last = acc.at(-1)
    if (last?.[0].term[0] === s.term[0]) last.push(s)
    else acc.push([s])
    return acc
  }, [])
  return (
    <div className="cr-box cr-grid s-grid cols-2" style={{ '--cols': Math.min(years.length, 2) }}>
      {years.map((list) => (
        <div key={list[0].term} className="cr-year">
          {list.map((s) => (
            <section key={s.term} aria-label={`${s.term} 학기`}>
              <h3>{s.term}</h3>
              {s.courses.length ? <ul>{cells(s.courses)}</ul> : <p className="cr-none">과목 없음</p>}
            </section>
          ))}
        </div>
      ))}
    </div>
  )
}
const isTerm = (s) => /^\d-\d$/.test(s.term)

// 묶음: 추천 비교과처럼 묶음마다 세로 칸 하나. 한 줄에 최대 3개
function Areas({ areas }) {
  const cols = areas.length === 4 ? 2 : Math.min(areas.length, 3)
  return (
    <div className={`cr-box cr-grid s-grid cols-${cols}`} style={{ '--cols': cols }}>
      {areas.map((a, i) => (
        <section key={a.label || i} className="cr-area">
          {a.label && (
            <h3>
              {a.label}
              <span>{a.count}개</span>
            </h3>
          )}
          {a.count ? <ul>{a.cells}</ul> : <p className="cr-none">정보 없음</p>}
        </section>
      ))}
    </div>
  )
}
const courseArea = (label, courses) => ({ label, count: courses.length, cells: cells(courses) })

// 로드맵 만드는 중 카드: 진로로드맵과 같은 API로 직업 분석(필요하면) → 1위 트랙 세트 로드맵을 실제로 만든다 (서버에 저장)
//   다 만들면 onBuilt()로 같은 질문을 다시 물어 답을 저장된 로드맵으로 바꾼다
const BUILD_TEXT = {
  making: '로드맵을 만들고 있어요. 시간이 오래 걸릴 수 있어요.',
  analyzing: '직업을 분석하고 있어요. 처음 분석하는 직업은 몇 분 걸릴 수 있어요.',
  done: '로드맵을 만들었어요. 진로로드맵에서 확인해 보세요.',
  noTracks: '이 직업에 맞는 트랙을 찾지 못해 로드맵을 만들 수 없어요.',
  analysisFailed: '이 직업을 분석하지 못했어요.',
  failed: '로드맵을 만들지 못했어요.',
}
const BUILD_WAITING = new Set(['making', 'analyzing'])
const BUILD_RETRY = new Set(['analysisFailed', 'failed'])

function BuildingCard({ card, onRoadmap, onBuilt }) {
  const [step, setStep] = useState('making')
  const [attempt, setAttempt] = useState(0) // '다시 시도'를 누른 횟수
  const builtRef = useRef(onBuilt) // 만드는 동안 대화가 바뀌어도 마지막 onBuilt를 부른다
  builtRef.current = onBuilt

  useEffect(() => {
    let alive = true
    const isAlive = () => alive
    const run = async () => {
      const jobSets = await getJobSets(card.job.name, { onAnalyzing: () => setStep('analyzing'), isAlive })
      if (!jobSets || !alive) return
      const set = jobSets.sets[0]?.set // 1위 트랙 세트 (검색이 보여 주는 기본 로드맵)
      if (!set) return setStep('noTracks')
      setStep('making')
      await getRoadmap(card.job.name, set)
      if (!alive) return
      const replaced = await builtRef.current?.()
      if (alive && !replaced) setStep('done')
    }
    run().catch((e) => {
      console.info('[api] 검색: 로드맵을 만들지 못함:', e.message)
      if (alive) setStep(e.status === ANALYSIS_FAILED ? 'analysisFailed' : 'failed')
    })
    return () => {
      alive = false
    }
  }, [card.job.name, attempt])

  return (
    <CardFrame card={card} onRoadmap={onRoadmap}>
      <div className="cr-box cr-empty s-building" role="status">
        {BUILD_WAITING.has(step) && <Dots />}
        {BUILD_TEXT[step]}
        {BUILD_RETRY.has(step) && (
          <button type="button" onClick={() => (setStep('making'), setAttempt((n) => n + 1))}>다시 시도하기</button>
        )}
      </div>
    </CardFrame>
  )
}

// 기다리는 동안의 점 세 개
export const Dots = () => <span className="s-dots" aria-hidden="true"><i /><i /><i /></span>

function CardBody({ card }) {
  switch (card.kind) {
    case 'semesters': {
      const { semesters } = card
      if (semesters.length > 1 && semesters.every(isTerm)) return <Terms terms={semesters} />
      return <Areas areas={semesters.map((s) => courseArea(s.term, s.courses))} />
    }
    case 'groups':
      return <Areas areas={card.groups.map((g) => courseArea(g.label, g.courses))} />
    case 'profile':
      return (
        <>
          {card.description && <p className="s-desc">{card.description}</p>}
          <Areas
            areas={[...card.rows.map((r) => ({ label: r.label, items: r.items.map((name) => ({ name })) })), card.courses]
              .filter((r) => r.items.length)
              .map((r) => courseArea(r.label, r.items))}
          />
        </>
      )
    case 'programs':
      // 비교과: 누르면 비교과 페이지를 새 탭으로 연다
      return <Areas areas={card.groups.map((g) => ({ label: g.label, count: g.programs.length, cells: g.programs.map((p) => <Program key={p.id} program={p} />) }))} />
    case 'course':
      // 같은 이름 과목이 여러 개면(학수번호가 다름) 개설 트랙별로 나눠 보여 준다
      return (
        <div className="cr-box">
          {card.variants.map((v) => (
            <section className="s-row" key={v.key}>
              <h3>
                {v.label}
                <span>{v.sub}</span>
              </h3>
              <dl>
                <dt>권장 학기</dt>
                <dd>{v.semesters.join(', ') || '정보 없음'}</dd>
                <dt>선수 과목</dt>
                <dd>{v.prerequisites.join(', ') || '없음'}</dd>
                <dt>트랙</dt>
                <dd>{v.tracks.map((t) => `${t.name}(${t.tag})`).join(', ') || '정보 없음'}</dd>
              </dl>
              {v.description && <p>{v.description}</p>}
            </section>
          ))}
        </div>
      )
    case 'jobs':
      return (
        <div className="cr-box">
          {card.jobs.map((j) => (
            <section className="s-row" key={j.name}>
              <h3>
                {j.name}
                <span>{j.field}</span>
              </h3>
              <p>{j.reason}</p>
              {j.duties?.length > 0 && (
                <dl>
                  <dt>직무</dt>
                  <dd>{j.duties.join(', ')}</dd>
                </dl>
              )}
            </section>
          ))}
        </div>
      )
    default:
      return null
  }
}

function Program({ program: p }) {
  const inner = (
    <>
      <div>
        <span>{p.title}</span>
        <small>{p.meta}</small>
      </div>
      <em>+{p.point}</em>
    </>
  )
  return <li className="program two">{p.url ? <a href={p.url} target="_blank" rel="noopener noreferrer">{inner}</a> : <div>{inner}</div>}</li>
}

export function SearchCards({ cards, onRoadmap, onBuilt }) {
  return cards.map((card, i) =>
    card.kind === 'building' ? (
      <BuildingCard key={i} card={card} onRoadmap={onRoadmap} onBuilt={onBuilt} />
    ) : (
      <CardFrame key={i} card={card} onRoadmap={onRoadmap}>
        <CardBody card={card} />
      </CardFrame>
    ),
  )
}
