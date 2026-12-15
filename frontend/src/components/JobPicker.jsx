import { useEffect, useState } from 'react'
import { FIELDS, findJob } from '../data/jobs.js'

// 분야 고르기 → 세부 직업 고르기 두 단계 모달
export default function JobPicker({ currentJobId, onPick, onClose }) {
  const [fieldId, setFieldId] = useState(() => findJob(currentJobId)?.field.id ?? null)
  const field = FIELDS.find((f) => f.id === fieldId)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="picker" role="dialog" aria-modal="true" aria-labelledby="picker-title">
        <div className="picker-top">
          <div className="crumb">
            <span>직업 분야</span>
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
              ×
            </button>
          </div>
        </div>
        <h2 id="picker-title">{field ? '세부 직업을 선택하세요' : '어떤 분야를 선택할까요?'}</h2>

        <div className="cards">
          {field
            ? field.jobs.map((job) => (
                <button
                  key={job.id}
                  className={job.id === currentJobId ? 'card current' : 'card'}
                  style={{ background: field.color, color: field.ink }}
                  onClick={() => onPick(job.id)}
                >
                  <span className="card-head">
                    <b>{job.name}</b>
                    {job.id === currentJobId && <em>현재 직업</em>}
                  </span>
                  <span className="card-icon">{job.icon}</span>
                  <span className="card-desc">{job.desc}</span>
                </button>
              ))
            : FIELDS.map((f) => (
                <button key={f.id} className="card" style={{ background: f.color, color: f.ink }} onClick={() => setFieldId(f.id)}>
                  <span className="card-head">
                    <b>{f.name}</b>
                    <em>{f.jobs.length}개 직업</em>
                  </span>
                  <span className="card-icon">{f.icon}</span>
                  <span className="card-desc">{f.desc}</span>
                </button>
              ))}
        </div>
      </div>
    </div>
  )
}
