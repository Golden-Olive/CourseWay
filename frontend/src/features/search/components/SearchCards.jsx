// 검색 답변 아래 카드 (화면용 카드 형태는 searchAdapter.js 참고)
import { Fragment } from 'react'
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

function Card({ card, onRoadmap }) {
  switch (card.kind) {
    case 'semesters':
      return (
        <div className="rec">
          <CardHead title={card.title} link={card.link} onLink={onRoadmap} />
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
    case 'profile':
      return (
        <div className="rec">
          <CardHead title={card.title} link={card.link} onLink={onRoadmap} />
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

export function SearchCards({ cards, onRoadmap }) {
  return cards.map((c, i) => <Card key={i} card={c} onRoadmap={onRoadmap} />)
}
