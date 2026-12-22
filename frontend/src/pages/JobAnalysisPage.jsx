import { useEffect, useMemo, useState } from 'react'
import { loadJobAnalysis } from '../features/jobAnalysis/jobAnalysisService.js'
import { buildingStates, certificateStatus, compareCompany, rankCompanies, summarize } from '../features/jobAnalysis/analysis.js'
import CompetencyCity3D from '../features/jobAnalysis/components/CompetencyCity3D.jsx'
import CompetencyList from '../features/jobAnalysis/components/CompetencyList.jsx'
import StatBar from '../features/jobAnalysis/components/StatBar.jsx'
import CompanyHeader from '../features/jobAnalysis/components/CompanyHeader.jsx'
import RadarChart from '../features/jobAnalysis/components/RadarChart.jsx'
import FulfillmentBar from '../features/jobAnalysis/components/FulfillmentBar.jsx'
import TipBubble from '../features/jobAnalysis/components/TipBubble.jsx'
import CompanyList from '../features/jobAnalysis/components/CompanyList.jsx'

// 직무분석: 왼쪽은 내 역량 3D 도시, 오른쪽은 기업별 요구 역량 비교
// 이 화면은 데이터를 불러오고 선택 상태만 들고 있으며, 계산은 analysis.js, 그리기는 각 컴포넌트가 맡는다
export default function JobAnalysisPage({ user }) {
  const [model, setModel] = useState(null)
  const [companyId, setCompanyId] = useState(null)
  const [competencyId, setCompetencyId] = useState(null)
  const [order, setOrder] = useState('desc')

  useEffect(() => {
    let alive = true
    loadJobAnalysis(user).then(({ model: m }) => alive && setModel(m))
    return () => {
      alive = false
    }
  }, [user])

  const company = model?.companies.find((c) => c.id === companyId) ?? null
  const comparison = useMemo(() => (model && company ? compareCompany(model, company) : null), [model, company])
  const states = useMemo(() => (model ? buildingStates(model, comparison) : null), [model, comparison])
  const summary = useMemo(() => (model ? summarize(model) : null), [model])
  const ranked = useMemo(() => (model ? rankCompanies(model, order) : []), [model, order])
  const certificates = useMemo(() => (model && company ? certificateStatus(model, company) : []), [model, company])

  if (!model) {
    return (
      <main className="ja-page">
        <p className="ja-loading">역량을 불러오는 중이에요…</p>
      </main>
    )
  }

  return (
    <main className="ja-page">
      <section className="ja-left" aria-label="나의 역량">
        <header className="ja-title-row">
          <img className="ja-title-bugi" src="/bugi-guide.png" alt="" />
          <div>
            <h2 className="ja-title">{user ? `${user.name}의` : '나의'} 직무분석</h2>
            <p className="ja-title-sub">내 역량과 기업이 원하는 역량을 비교해 봐요</p>
          </div>
        </header>
        <ul className="ja-legend">
          <li><i className="is-met" />충족</li>
          <li><i className="is-short" />부족</li>
          <li><i className="is-base" />보유 역량</li>
        </ul>
        <div className="ja-stage">
          <CompetencyCity3D competencies={model.competencies} states={states} selectedId={competencyId} onSelect={setCompetencyId} />
          <CompetencyList competencies={model.competencies} states={states} selectedId={competencyId} onSelect={setCompetencyId} />
        </div>
        <StatBar summary={summary} comparison={comparison} />
      </section>

      <section className="ja-card ja-right" aria-label="기업별 요구 역량">
        <CompanyHeader company={company} certificates={certificates} />
        <RadarChart key={company?.id ?? 'empty'} items={comparison?.items ?? null} />
        <FulfillmentBar comparison={comparison} />
        <TipBubble company={company} comparison={comparison} certificates={certificates} />
        <CompanyList
          ranked={ranked}
          selectedId={companyId}
          order={order}
          onOrder={setOrder}
          onSelect={setCompanyId}
        />
      </section>
    </main>
  )
}
