import { useEffect, useMemo, useRef } from 'react'
import { createPortal } from 'react-dom'
import * as THREE from 'three'
import { buildingStates, certificateStatus, compareCompany, josa, rankCompanies, summarize } from '../analysis.js'
import { snapshotCity } from './city/citySnapshot.js'
import { savePagesAsPdf } from './savePagesAsPdf.js'
import { SITE } from '../../../shared/config/site.js'
import CompetencyList from './CompetencyList.jsx'
import StatBar from './StatBar.jsx'
import CompanyDetail from './CompanyDetail.jsx'
import CompanyList from './CompanyList.jsx'

const TARGET = new THREE.Vector3(0, 1.1, 0)
// 도시 그림 크기: 쪽 너비 1440px에서 도시가 차지하는 자리와 같다
const WIDE = { width: 984, height: 550, viewHeight: 9.7 }
const HALF = { width: 784, height: 760, viewHeight: 13.5 }

const FIRST_PAGE_COMPANIES = 6 // 1쪽 아래에 놓을 수 있는 기업 수. 넘으면 목록을 다음 쪽으로 옮긴다
const LIST_PAGE_COMPANIES = 24 // 목록만 있는 쪽에 들어가는 기업 수

const chunk = (list, size) => Array.from({ length: Math.ceil(list.length / size) }, (_, i) => list.slice(i * size, (i + 1) * size))

// '당근이 요구하는 역량'. 토스(비바리퍼블리카)처럼 괄호로 끝나면 괄호 안 마지막 글자로 조사를 고른다
const needsTitle = (name) => `${name}${josa(name.replace(/\)$/, ''), '이', '가')} 요구하는 역량`

// 쪽마다 아래에 저장한 날짜와 쪽 번호
function Foot({ caption, page, pages }) {
  return <footer className="ja-report-foot"><span>{caption}</span><span>{page} / {pages}</span></footer>
}

// 왼쪽: 제목 + 도시 그림 + 요약
function City({ title, shot, summary, comparison }) {
  return (
    <div className="ja-left">
      <header className="cr-head"><h2>{title}</h2></header>
      <div className="ja-stage ja-report-city" style={{ aspectRatio: `${shot.width} / ${shot.height}` }}>
        <img src={shot.src} alt="" />
        {shot.labels.map((l) => (
          <div key={l.id} className={`ja-city-label is-${l.state}`} style={{ left: `${l.x}%`, top: `${l.y}%`, zIndex: l.z, transform: 'translate(-50%, -100%)' }}>
            <span className="ja-mark">{l.name}</span>
          </div>
        ))}
      </div>
      <StatBar summary={summary} comparison={comparison} />
    </div>
  )
}

// PDF로 저장할 문서. 화면 밖에 그려 두고 쪽마다 찍는다
// 1쪽: 도시 + 보유 역량 + 추천 기업 / 다음 쪽부터: 기업마다 도시 + 비교. 기업이 6곳을 넘으면 목록만 따로 한 쪽
export default function PrintReport({ model, userName, studentId, onDone }) {
  const rootRef = useRef(null)
  const title = `${userName ? `${userName} 님의` : '나의'} 역량분석`
  const data = useMemo(() => {
    const ranked = rankCompanies(model, 'desc')
    const details = ranked.map(({ company }) => {
      const comparison = compareCompany(model, company)
      return { company, comparison, states: buildingStates(model, comparison), certificates: certificateStatus(model, company) }
    })
    const [cover, ...shots] = snapshotCity(model.competencies, TARGET, [
      { ...WIDE, states: buildingStates(model, null) },
      ...details.map((d) => ({ ...HALF, states: d.states })),
    ])
    return { ranked, cover, details: details.map((d, i) => ({ ...d, shot: shots[i] })), summary: summarize(model) }
  }, [model])

  // 문서가 그려지면 PDF 파일로 만들어 내려받는다
  useEffect(() => {
    let cancelled = false
    savePagesAsPdf(rootRef.current, `${SITE.name}_${studentId ?? '나'}_역량분석.pdf`, () => cancelled)
      .catch((error) => {
        console.error('[역량분석] PDF 저장 실패:', error)
        if (!cancelled) window.alert('PDF를 만들지 못했어요. 다시 눌러 주세요.')
      })
      .finally(() => {
        if (!cancelled) onDone()
      })
    return () => {
      cancelled = true
    }
  }, [data, studentId, onDone])

  const { ranked, details } = data
  const listPages = ranked.length > FIRST_PAGE_COMPANIES ? chunk(ranked, LIST_PAGE_COMPANIES) : []
  const pages = 1 + listPages.length + details.length
  const date = new Date().toLocaleDateString('ko-KR', { year: 'numeric', month: 'long', day: 'numeric' })
  const caption = `${SITE.name} · ${title} · ${date} 저장`

  return createPortal(
    <div className="ja-report" ref={rootRef}>
      <section className="ja-page ja-report-page">
        <City title={title} shot={data.cover} summary={data.summary} />
        <div className="ja-side"><CompetencyList competencies={model.competencies} /></div>
        {ranked.length > 0 && listPages.length === 0 && <div className="ja-report-list"><CompanyList ranked={ranked} /></div>}
        <Foot caption={caption} page={1} pages={pages} />
      </section>

      {listPages.map((list, i) => (
        <section key={i} className="ja-page ja-report-page">
          <div className="ja-report-list"><CompanyList ranked={list} total={ranked.length} /></div>
          <Foot caption={caption} page={2 + i} pages={pages} />
        </section>
      ))}

      {details.map(({ company, comparison, certificates, shot }, i) => (
        <section key={company.id} className="ja-page ja-report-page is-open">
          <City title={needsTitle(company.name)} shot={shot} summary={data.summary} comparison={comparison} />
          <div className="ja-side"><CompanyDetail company={company} comparison={comparison} certificates={certificates} /></div>
          <Foot caption={caption} page={2 + listPages.length + i} pages={pages} />
        </section>
      ))}
    </div>,
    document.body,
  )
}
