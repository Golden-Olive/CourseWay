// 검색 답변 아래 카드 (화면용 카드 형태는 searchAdapter.js 참고)
//   onRoadmap(job): '진로로드맵에서 전체 보기' (job이 있으면 그 직업을 고른 상태로 연다)
//   onBuilt(): 만드는 중 카드가 로드맵을 다 만들었을 때. 답을 바꿨으면 true
import { Fragment, useEffect, useRef, useState } from 'react'
import { ANALYSIS_FAILED, getJobSets, getRoadmap } from '../../roadmap/api.js'
import './searchCards.css'

const CapIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6.5l8-3.5 8 3.5-8 3.5z" /><path d="M7 8.5v5c0 1.5 2.2 3 5 3s5-1.5 5-3v-5" /></svg>
)

function CardHead({ title, link, onLink }) {
  return (
    <div className="rec-head">
      <span><CapIcon />{title}</span>
      {link && <button onClick={onLink}>{link} ›</button>}
    </div>
  )
}

// 칸 하나 (학기 또는 이수구분 묶음)
function Box({ label, courses }) {
  return (
    <div className="rec-sem">
      <div className="rec-term">{label}<small>{courses.length}과목</small></div>
      {courses.length > 0 ? (
        <ul>
          {courses.map((c) => (
            <li key={c.name}>{c.name}{c.tag && <em>{c.tag}</em>}</li>
          ))}
        </ul>
      ) : (
        <p className="sc-empty">과목 없음</p>
      )}
    </div>
  )
}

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
    <div className="rec">
      <CardHead title={card.title} link={card.link} onLink={() => onRoadmap(card.job)} />
      <div className="sc-building" role="status">
        {BUILD_WAITING.has(step) && <span className="sc-dots" aria-hidden="true"><i /><i /><i /></span>}
        <p>{BUILD_TEXT[step]}</p>
        {BUILD_RETRY.has(step) && (
          <button type="button" onClick={() => (setStep('making'), setAttempt((n) => n + 1))}>다시 시도하기</button>
        )}
      </div>
      {card.tracks.length > 0 && <div className="sc-tags sc-build-tracks">{card.tracks.map((t) => <span key={t}>{t}</span>)}</div>}
    </div>
  )
}

function Card({ card, onRoadmap, onBuilt }) {
  switch (card.kind) {
    case 'building':
      return <BuildingCard card={card} onRoadmap={onRoadmap} onBuilt={onBuilt} />
    case 'semesters':
      return (
        <div className="rec">
          <CardHead title={card.title} link={card.link} onLink={() => onRoadmap(card.job)} />
          <div className={card.wide ? 'rec-sems sc-wide' : 'rec-sems'}>
            {card.semesters.map((s) => <Box key={s.term} label={s.term} courses={s.courses} />)}
          </div>
        </div>
      )
    case 'groups':
      return (
        <div className="rec">
          <CardHead title={card.title} />
          <div className="rec-sems">
            {card.groups.map((g) => <Box key={g.label} label={g.label} courses={g.courses} />)}
          </div>
        </div>
      )
    case 'course':
      // 같은 이름 과목이 여러 개면(학수번호가 다름) 개설 트랙별로 칸을 나눠 보여 준다
      return (
        <div className="rec">
          <CardHead title={card.title} />
          {card.note && <p className="sc-note">{card.note}</p>}
          {card.variants.map((v) => (
            <div className="sc-variant" key={v.key}>
              <div className="sc-variant-head">
                {v.label && <b>{v.label}</b>}
                <small>{v.sub}</small>
              </div>
              <dl className="sc-info">
                <dt>권장 학기</dt><dd>{v.semesters.join(', ') || '정보 없음'}</dd>
                <dt>선수 과목</dt><dd>{v.prerequisites.join(', ') || '없음'}</dd>
                <dt>트랙</dt>
                <dd className="sc-tags">
                  {v.tracks.length ? v.tracks.map((t) => <span key={t.name}>{t.name}<em>{t.tag}</em></span>) : '정보 없음'}
                </dd>
              </dl>
              {v.description && <p className="sc-desc">{v.description}</p>}
            </div>
          ))}
        </div>
      )
    case 'jobs':
      return (
        <div className="rec">
          <CardHead title={card.title} />
          <ul className="sc-jobs">
            {card.jobs.map((j) => (
              <li key={j.name}>
                <b>{j.name}</b>{j.field && <small>{j.field}</small>}
                <p>{j.reason}</p>
                {j.duties?.length > 0 && <div className="sc-tags">{j.duties.map((d) => <span key={d}>{d}</span>)}</div>}
              </li>
            ))}
          </ul>
        </div>
      )
    case 'programs':
      // 비교과: 이름을 누르면 비교과 페이지를 새 탭으로 연다
      return (
        <div className="rec">
          <CardHead title={card.title} link={card.link} onLink={() => onRoadmap(card.job)} />
          {card.groups.map((g, gi) => (
            <div className="sc-progs" key={g.label || gi}>
              {g.label && <b className="sc-prog-label">{g.label}</b>}
              <ul>
                {g.programs.map((p) => (
                  <li key={p.id}>
                    {p.url ? <a href={p.url} target="_blank" rel="noopener noreferrer">{p.title}</a> : <span>{p.title}</span>}
                    <small>{p.meta}</small>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )
    case 'profile':
      return (
        <div className="rec">
          <CardHead title={card.title} link={card.link} onLink={() => onRoadmap(card.job)} />
          {card.description && <p className="sc-desc">{card.description}</p>}
          <dl className="sc-info">
            {card.rows.map((r) => (
              <Fragment key={r.label}>
                <dt>{r.label}</dt>
                <dd className="sc-tags">{r.items.length ? r.items.map((x) => <span key={x}>{x}</span>) : '정보 없음'}</dd>
              </Fragment>
            ))}
          </dl>
          {card.courses.items.length > 0 && (
            <div className="rec-sems sc-one">
              <Box label={card.courses.label} courses={card.courses.items} />
            </div>
          )}
        </div>
      )
    default:
      return null
  }
}

export function SearchCards({ cards, onRoadmap, onBuilt }) {
  return cards.map((c, i) => <Card key={i} card={c} onRoadmap={onRoadmap} onBuilt={onBuilt} />)
}
