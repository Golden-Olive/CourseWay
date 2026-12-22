import { useEffect, useMemo, useRef, useState } from 'react'
import { byName } from '../../../shared/sort.js'

// 직업 선택 화면(ModalContainer 안에 넣어 쓴다): 분야 → 직업 순서로 펼쳐 고르고, 위 검색창으로 직업 이름을 바로 찾을 수도 있다.
//   fields: 분야 목록(서버 GET /fields를 화면용으로 바꾼 것). null이면 아직 불러오는 중.
//           분야와 직업 모두 가나다순으로 보여 준다
//   failed: 서버에서 목록을 받지 못함
//   warn: 직업 없이 닫으려 한 횟수. 0보다 크면 직업을 먼저 고르라는 알림을 띄운다
const squash = (s) => s.replace(/\s+/g, '').toLowerCase()

export default function JobPicker({ fields: rawFields, failed = false, warn = 0, currentJobId, onPick, onClose }) {
  const fields = useMemo(() => rawFields?.map((f) => ({ ...f, jobs: [...f.jobs].sort(byName) })).sort(byName) ?? null, [rawFields])
  const FIELDS = fields ?? []
  const [fieldId, setFieldId] = useState(null)
  const [jobId, setJobId] = useState(currentJobId ?? null)
  const [query, setQuery] = useState('')
  const [hit, setHit] = useState(0) // 검색 결과에서 고른 줄
  const inputRef = useRef(null)

  // 처음 열 때: 현재 직업의 분야를 펼쳐 둔다. 없으면 첫 분야.
  useEffect(() => {
    if (!fields?.length || fieldId !== null) return
    const mine = fields.find((f) => f.jobs.some((j) => j.id === currentJobId))
    setFieldId((mine ?? fields[0]).id)
  }, [fields, currentJobId, fieldId])

  const field = FIELDS.find((f) => f.id === fieldId)
  const q = squash(query)
  const results = useMemo(
    () => (q ? FIELDS.flatMap((f) => f.jobs.filter((j) => squash(j.name).includes(q)).map((job) => ({ job, field: f }))) : []),
    [FIELDS, q],
  )
  useEffect(() => setHit(0), [q])

  // 지금 고른 직업(검색 중이면 검색 결과에서 고른 줄)
  const chosen = q ? results[hit] : field?.jobs.find((j) => j.id === jobId) && { job: field.jobs.find((j) => j.id === jobId), field }
  const start = (c = chosen) => c && onPick(c.job.id)

  const onSearchKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setHit((h) => Math.min(h + 1, results.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setHit((h) => Math.max(h - 1, 0)) }
    else if (e.key === 'Enter') { e.preventDefault(); start() }
  }

  // 분야를 바꾸면 이전 분야에서 고른 직업은 해제한다
  const pickField = (id) => {
    setFieldId(id)
    if (!FIELDS.find((f) => f.id === id)?.jobs.some((j) => j.id === jobId)) setJobId(null)
  }

  const mark = (name) => {
    const i = squash(name).indexOf(q)
    if (!q || i < 0) return name
    // 공백을 뺀 글자 위치를 원래 글자 위치로 되돌린다
    const map = [...name].map((c, k) => [c, k]).filter(([c]) => !/\s/.test(c)).map(([, k]) => k)
    const a = map[i]
    const b = map[i + q.length - 1] + 1
    return (
      <>
        {name.slice(0, a)}
        <mark>{name.slice(a, b)}</mark>
        {name.slice(b)}
      </>
    )
  }

  return (
    <div className="jp">
      <div className="jp-top">
        <h2 id="modal-title">어떤 직업으로 상상로드를 그려 볼까요?</h2>
        <button className="jp-x" aria-label="닫기" onClick={onClose}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M5 5l14 14M19 5L5 19" />
          </svg>
        </button>
      </div>
      {failed && <p className="jp-notice">서버에서 직업 목록을 불러오지 못했어요. 서버가 켜져 있는지 확인해 주세요.</p>}
      {warn > 0 && (
        <p key={warn} className="jp-warn" role="alert">
          직업을 먼저 선택해 주세요. 직업을 고르고 '시작'을 눌러야 상상로드를 볼 수 있어요.
        </p>
      )}

      <label className="jp-search">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="11" cy="11" r="7" />
          <path d="M20 20l-4-4" />
        </svg>
        <input
          ref={inputRef}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={onSearchKey}
          placeholder="직업 이름을 검색하세요  예) 웹 개발자"
          aria-label="직업 이름 검색"
          autoComplete="off"
        />
        {query && (
          <button type="button" className="clear" onClick={() => { setQuery(''); inputRef.current?.focus() }}>
            지우기 ✕
          </button>
        )}
      </label>

      {!fields ? (
        <p className="picker-loading">분야 목록을 불러오는 중이에요</p>
      ) : q ? (
        <div className="jp-res">
          <div className="rh">검색 결과 {results.length}개</div>
          {results.length ? (
            <ul>
              {results.map((r, i) => (
                <li key={r.job.id} className={i === hit ? 'on' : undefined} onMouseEnter={() => setHit(i)} onClick={() => start(r)}>
                  <b>{mark(r.job.name)}</b>
                  <span>{r.field.name}</span>
                  {r.job.id === currentJobId && <span className="cur">현재 직업</span>}
                  {i === hit && <span className="go">선택 →</span>}
                </li>
              ))}
            </ul>
          ) : (
            <div className="jp-empty">'{query}'에 맞는 직업이 없어요</div>
          )}
        </div>
      ) : (
        <div className="jp-cols">
          <div className="jp-col">
            <h3>직업 분야</h3>
            <ul>
              {FIELDS.map((f) => (
                <li key={f.id} className={f.id === fieldId ? 'on' : undefined} onClick={() => pickField(f.id)}>
                  {f.name}
                  <span className="n">{f.jobs.length}</span>
                  <svg className="chev" viewBox="0 0 14 14" aria-hidden="true">
                    <path d="M5 2l5 5-5 5" />
                  </svg>
                </li>
              ))}
            </ul>
          </div>
          <div className="jp-col jobs">
            <h3>
              직업 <span>{field?.jobs.length ?? 0}개</span>
            </h3>
            <ul>
              {field?.jobs.map((j) => (
                <li key={j.id} className={j.id === jobId ? 'on' : undefined} onClick={() => setJobId(j.id)} onDoubleClick={() => onPick(j.id)}>
                  {j.name}
                  {j.id === jobId && (
                    <svg className="sel" viewBox="0 0 24 24" role="img" aria-label="선택됨">
                      <circle cx="12" cy="12" r="12" />
                      <path d="M7 12.4l3.4 3.4L17 9.2" />
                    </svg>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="jp-foot">
        <div className="jp-path">
          {chosen ? (
            <>
              {chosen.field.name}
              <i>›</i>
              <b>{chosen.job.name}</b>
            </>
          ) : (
            <>
              {field?.name ?? '직업 분야'}
              <i>›</i>
              <span style={{ color: '#a3abbb' }}>직업을 선택하세요</span>
            </>
          )}
        </div>
        <button className={chosen ? 'jp-go' : 'jp-go off'} disabled={!chosen} onClick={() => start()}>
          시작 →
        </button>
      </div>
    </div>
  )
}
