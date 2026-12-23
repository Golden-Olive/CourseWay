import { useCallback, useEffect, useMemo, useState } from 'react'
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
import PrintReport from '../features/jobAnalysis/components/PrintReport.jsx'
import { ChevronIcon } from '../features/jobAnalysis/components/icons.jsx'
import SavePdfButton from '../features/roadmap/components/SavePdfButton.jsx'

// 직무분석 흐름: ① 내 역량 3D 도시(전체 화면) → ② '맞춤 기업 찾기'로 추천 기업 패널 열기 → ③ 기업을 누르면 분석 화면
// 이 화면은 데이터를 불러오고 선택 상태만 들고 있으며, 계산은 analysis.js, 그리기는 각 컴포넌트가 맡는다
export default function JobAnalysisPage({ user }) {
  const [model, setModel] = useState(null)
  const [companyId, setCompanyId] = useState(null)
  const [competencyId, setCompetencyId] = useState(null)
  const [order, setOrder] = useState('desc')
  const [open, setOpen] = useState(false) // 오른쪽 추천 기업 패널
  const [saving, setSaving] = useState(false) // PDF 저장용 문서를 만드는 중
  const finishSaving = useCallback(() => setSaving(false), [])

  const closePanel = () => {
    setOpen(false)
    setCompanyId(null)
  }

  // Esc: 분석 화면 → 목록 → 3D 도시 순서로 한 단계씩 돌아간다
  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key !== 'Escape') return
      if (companyId) setCompanyId(null)
      else setOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, companyId])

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
    <main className={open ? 'ja-page is-open' : 'ja-page'}>
      <section className="ja-left" aria-label="나의 역량">
        <header className="ja-title-row">
          <img className="ja-title-bugi" src="/bugi-guide.png" alt="" />
          <div>
            <h2 className="ja-title">{user ? `${user.name}의` : '나의'} 직무역량 분석</h2>
            <p className="ja-title-sub">내 역량과 기업이 원하는 역량을 비교해 봐요</p>
          </div>
          <SavePdfButton onClick={() => setSaving(true)} disabled={saving} label={saving ? '저장 중…' : undefined} />
        </header>
        {!open && (
          <button
            type="button"
            className="ja-cta"
            onClick={() => {
              setOrder('desc') // 열 때는 항상 충족률 높은순
              setOpen(true)
            }}
          >
            <span>
              <b>맞춤 기업 찾기</b>
              <small>내 역량에 맞는 기업 {ranked.length}곳</small>
            </span>
            <ChevronIcon />
          </button>
        )}
        <div className="ja-stage">
          <CompetencyCity3D competencies={model.competencies} states={states} selectedId={competencyId} onSelect={setCompetencyId} />
          <CompetencyList competencies={model.competencies} states={states} selectedId={competencyId} onSelect={setCompetencyId} compact={open} />
        </div>
        <StatBar summary={summary} comparison={comparison} />
      </section>

      <section className="ja-card ja-right" aria-label="기업별 요구 역량">
        <div className="ja-panel">
          <div className="ja-panel-bar">
            {company ? (
              <button type="button" className="ja-back" onClick={() => setCompanyId(null)}>
                <ChevronIcon />
                추천 기업 목록
              </button>
            ) : (
              <p>기업을 선택하면, 기업의 인재상과 내가 가진 역량을 비교해요</p>
            )}
            <button type="button" className="ja-close" onClick={closePanel} aria-label="추천 기업 닫기">✕</button>
          </div>
          {company ? (
            <div className="ja-detail">
              <CompanyHeader company={company} certificates={certificates} />
              <RadarChart key={company.id} items={comparison.items} />
              <FulfillmentBar comparison={comparison} />
              <TipBubble company={company} comparison={comparison} certificates={certificates} />
            </div>
          ) : (
            <CompanyList
              ranked={ranked}
              selectedId={companyId}
              order={order}
              onOrder={setOrder}
              onSelect={setCompanyId}
            />
          )}
        </div>
      </section>
      {saving && <PrintReport model={model} userName={user?.name} studentId={user?.studentId} onDone={finishSaving} />}
    </main>
  )
}
