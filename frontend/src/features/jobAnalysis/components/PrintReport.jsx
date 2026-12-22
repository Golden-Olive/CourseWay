import { useEffect, useMemo, useRef } from 'react'
import { createPortal } from 'react-dom'
import * as THREE from 'three'
import { buildingStates, certificateStatus, compareCompany, josa, rankCompanies, summarize } from '../analysis.js'
import { snapshotCity } from './city/citySnapshot.js'
import CompetencyList from './CompetencyList.jsx'
import StatBar from './StatBar.jsx'
import CompanyHeader from './CompanyHeader.jsx'
import RadarChart from './RadarChart.jsx'
import FulfillmentBar from './FulfillmentBar.jsx'
import TipBubble from './TipBubble.jsx'
import CompanyList from './CompanyList.jsx'

const TARGET = new THREE.Vector3(0, 1.1, 0)
const WIDE = { width: 780, height: 570, viewHeight: 12.6 } // 첫 장: 도시를 크게, 옆에는 역량 목록
const HALF = { width: 500, height: 450, viewHeight: 14.5 } // 기업별 장: 왼쪽 절반
const nothing = () => {}

function CityImage({ shot }) {
  return (
    <div className="ja-report-city" style={{ aspectRatio: `${shot.width} / ${shot.height}` }}>
      <img src={shot.src} alt="" />
      {shot.labels.map((l) => (
        <div key={l.id} className={`ja-city-label is-${l.state}`} style={{ left: `${l.x}%`, top: `${l.y}%`, zIndex: l.z, transform: 'translate(-50%, -100%)' }}>
          <span>{l.name}</span>
        </div>
      ))}
    </div>
  )
}

function Title({ name, sub }) {
  return (
    <header className="ja-title-row">
      <img className="ja-title-bugi" src="/bugi-guide.png" alt="" />
      <div>
        <h2 className="ja-title">{name}</h2>
        <p className="ja-title-sub">{sub}</p>
      </div>
    </header>
  )
}

// PDF로 저장할 문서. 화면에는 보이지 않고 인쇄할 때만 나온다
// 1장: 나의 직무분석 3D + 역량 목록·지표 / 2장: 추천 기업 / 3장부터: 기업마다 3D + 분석 화면
export default function PrintReport({ model, userName, onDone }) {
  const rootRef = useRef(null)
  const title = `${userName ?? '나'}의 직무분석`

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

  // 그림이 모두 읽힌 뒤 인쇄 창을 연다
  useEffect(() => {
    let alive = true
    const images = [...rootRef.current.querySelectorAll('img')]
    const oldTitle = document.title
    const restore = () => {
      document.title = oldTitle
      onDone()
    }
    Promise.all(images.map((img) => img.decode().catch(nothing))).then(() => {
      if (!alive) return
      document.title = `직무분석_${userName ?? '나'}`
      window.addEventListener('afterprint', restore, { once: true })
      window.print()
    })
    return () => {
      alive = false
      window.removeEventListener('afterprint', restore)
      document.title = oldTitle
    }
  }, [data, userName, onDone])

  return createPortal(
    <div className="ja-page is-open ja-report" ref={rootRef}>
      <style>{'@page { size: A4 landscape; margin: 8mm; }'}</style>

      <section className="ja-report-page is-cover">
        <Title name={title} sub="내가 보유한 직무 역량" />
        <div className="ja-report-cover">
          <CityImage shot={data.cover} />
          <CompetencyList competencies={model.competencies} states={buildingStates(model, null)} selectedId={null} onSelect={nothing} />
        </div>
        <StatBar summary={data.summary} comparison={null} />
      </section>

      <section className="ja-report-page">
        <Title name="추천 기업" sub={`내 역량에 맞는 기업 ${data.ranked.length}곳`} />
        <div className="ja-report-list">
          <div className="ja-panel-bar" />
          <CompanyList ranked={data.ranked} selectedId={null} order="desc" onOrder={nothing} onSelect={nothing} />
        </div>
      </section>

      {data.details.map(({ company, comparison, states, certificates, shot }) => (
        <section key={company.id} className="ja-report-page is-detail">
          <div className="ja-left">
            <Title name={title} sub={`${company.name}${josa(company.name, '과', '와')} 비교`} />
            <div className="ja-stage">
              <CityImage shot={shot} />
              <CompetencyList competencies={model.competencies} states={states} selectedId={null} onSelect={nothing} compact />
            </div>
            <StatBar summary={data.summary} comparison={comparison} />
          </div>
          <div className="ja-card ja-right">
            <div className="ja-panel">
              <div className="ja-detail">
                <CompanyHeader company={company} certificates={certificates} />
                <RadarChart items={comparison.items} />
                <FulfillmentBar comparison={comparison} />
                <TipBubble company={company} comparison={comparison} certificates={certificates} />
              </div>
            </div>
          </div>
        </section>
      ))}
    </div>,
    document.body,
  )
}
