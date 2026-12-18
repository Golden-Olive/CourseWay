import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { FIELDS } from '../../../mocks/jobs.js'
import FieldIcon from '../../../shared/components/FieldIcon.jsx'

// 분야 고르기 → 세부 직업 고르기 두 단계 모달
export default function JobPicker({ currentJobId, onPick, onClose }) {
  const [fieldId, setFieldId] = useState(null) // 직업을 바꿀 때도 항상 분야 선택부터 시작
  const [height, setHeight] = useState(null)
  const inner = useRef(null)
  const field = FIELDS.find((f) => f.id === fieldId)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  // 카드 영역 높이가 바뀌면(예: 두 줄 → 한 줄) 모달이 부드럽게 줄어들고 늘어난다
  useLayoutEffect(() => {
    const el = inner.current
    const measure = () => setHeight(el.getBoundingClientRect().height)
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const cardClass = (id, extra = '') => `card${extra}`

  return (
    <div className="overlay dim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="picker" role="dialog" aria-modal="true" aria-labelledby="picker-title">
        <div className="picker-top">
          <div className="crumb">
            <span className="crumb-root">직업 분야</span>
            {field && (
              <>
                <span className="crumb-sep">›</span>
                <b style={{ color: field.ink }}>{field.name}</b>
              </>
            )}
          </div>
          <div className="picker-actions">
            {field && (
              <button className="back" onClick={() => setFieldId(null)}>
                ← 분야 다시 선택
              </button>
            )}
            <button className="close" aria-label="닫기" onClick={onClose}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M5 5l14 14M19 5L5 19" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              </svg>
            </button>
          </div>
        </div>
        <h2 id="picker-title">{field ? '세부 직업을 선택하세요' : '어떤 분야를 선택할까요?'}</h2>

        <div className="cards-wrap" style={height == null ? undefined : { height }}>
          <div ref={inner}>
          <div key={fieldId ?? 'fields'} className={field ? 'cards jobs' : 'cards'}>
            {field
              ? field.jobs.map((job, i) => (
                  <button
                    key={job.id}
                    className={cardClass(job.id, job.id === currentJobId ? ' current' : '')}
                    style={{ background: field.color, color: field.ink, '--i': i }}
                    onClick={() => onPick(job.id)}
                  >
                    <span className="card-head">
                      <b>{job.name}</b>
                      {job.id === currentJobId && <em>현재 직업</em>}
                    </span>
                    <span className="card-icon emoji">{job.icon}</span>
                    <span className="card-desc">{job.desc}</span>
                  </button>
                ))
              : FIELDS.map((f, i) => (
                  <button key={f.id} className={cardClass(f.id)} style={{ background: f.color, color: f.ink, '--i': i }} onClick={() => setFieldId(f.id)}>
                    <span className="card-head">
                      <b>{f.name}</b>
                      <span className="count">직업 {f.jobs.length}개</span>
                    </span>
                    <span className="card-icon">
                      <FieldIcon id={f.id} />
                    </span>
                    <span className="card-desc">{f.desc}</span>
                  </button>
                ))}
          </div>
          </div>
        </div>
      </div>
    </div>
  )
}
