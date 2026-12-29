import { useCallback, useEffect, useMemo, useState } from 'react'
import { loadJobAnalysis } from '../features/jobAnalysis/jobAnalysisService.js'
import { buildingStates, certificateStatus, compareCompany, rankCompanies, summarize } from '../features/jobAnalysis/analysis.js'
import CompetencyCity3D from '../features/jobAnalysis/components/CompetencyCity3D.jsx'
import CompetencyList from '../features/jobAnalysis/components/CompetencyList.jsx'
import StatBar from '../features/jobAnalysis/components/StatBar.jsx'
import CompanyDetail from '../features/jobAnalysis/components/CompanyDetail.jsx'
import CompanyList from '../features/jobAnalysis/components/CompanyList.jsx'
import PrintReport from '../features/jobAnalysis/components/PrintReport.jsx'
import { ChevronIcon, CloseIcon } from '../features/jobAnalysis/components/icons.jsx'
import SavePdfButton from '../features/roadmap/components/SavePdfButton.jsx'

// 역량분석 흐름: ① 3D 도시 + 보유 역량 → ② '맞춤 기업 찾기'를 누르면 오른쪽 칸이 추천 기업 목록으로 → ③ 기업을 누르면 그 기업과 비교
// 오른쪽 칸은 도시 옆에 따로 있어 도시를 가리지 않는다
// 이 화면은 데이터를 불러오고 선택 상태만 들고 있으며, 계산은 analysis.js, 그리기는 각 컴포넌트가 맡는다
export default function JobAnalysisPage({ user }) {
  const [model, setModel] = useState(null)
  const [companyId, setCompanyId] = useState(null)
  const [competencyId, setCompetencyId] = useState(null)
  const [order, setOrder] = useState('desc')
  const [open, setOpen] = useState(false) // 오른쪽 칸: false면 보유 역량, true면 추천 기업
  const [saving, setSaving] = useState(false) // PDF 저장용 문서를 만드는 중
  const finishSaving = useCallback(() => setSaving(false), [])

  const closePanel = () => {
    setOpen(false)
    setCompanyId(null)
  }

  // Esc: 기업 상세 → 목록 → 보유 역량 순서로 한 단계씩 돌아간다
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

  const close = (
    <button type="button" className="ja-close" onClick={closePanel} aria-label="추천 기업 닫기">
      <CloseIcon />
    </button>
  )

  return (
    <main className={open ? 'ja-page is-open' : 'ja-page'}>
      <section className="ja-left" aria-label="나의 역량">
        <header className="cr-head">
          <h2>{user ? `${user.name} 님의` : '나의'} 역량분석</h2>
          <SavePdfButton onClick={() => setSaving(true)} disabled={saving} label={saving ? '저장 중…' : undefined} />
        </header>
        <div className="ja-stage">
          <CompetencyCity3D competencies={model.competencies} states={states} selectedId={competencyId} onSelect={setCompetencyId} />
        </div>
        <StatBar summary={summary} comparison={comparison} />
      </section>

      {!open ? (
        <section key="skills" className="ja-side" aria-label="보유 역량">
          <CompetencyList competencies={model.competencies} selectedId={competencyId} onSelect={setCompetencyId} />
          <button
            type="button"
            className="ja-cta"
            onClick={() => {
              setOrder('desc') // 열 때는 항상 충족률 높은순
              setOpen(true)
            }}
          >
            맞춤 기업 찾기
            <ChevronIcon />
          </button>
        </section>
      ) : company ? (
        <section key={company.id} className="ja-side" aria-label={`${company.name} 비교`}>
          <CompanyDetail company={company} comparison={comparison} certificates={certificates}>
            <button type="button" className="ja-back" onClick={() => setCompanyId(null)}>
              <ChevronIcon />
              추천 기업 목록
            </button>
            {close}
          </CompanyDetail>
        </section>
      ) : (
        <section key="companies" className="ja-side" aria-label="추천 기업">
          <CompanyList ranked={ranked} order={order} onOrder={setOrder} onSelect={setCompanyId}>
            {close}
          </CompanyList>
        </section>
      )}
      {saving && <PrintReport model={model} userName={user?.name} studentId={user?.studentId} onDone={finishSaving} />}
    </main>
  )
}
