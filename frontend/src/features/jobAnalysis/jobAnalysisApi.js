// 직무분석 서버(GET /job-analysis) 호출. 직무분석 기능 전용이라 다른 기능의 api 파일과 따로 둔다.
// - 아직 백엔드에 이 API가 없으므로 .env에 VITE_JOB_ANALYSIS_API=on 일 때만 서버를 부른다 (그 전에는 예시 데이터 사용)
// - 서버 주소: VITE_SEARCH_API와 같은 백엔드 (없으면 http://localhost:8000)
const BASE = import.meta.env.VITE_SEARCH_API ?? 'http://localhost:8000'
const TIMEOUT_MS = 10000

export const isJobAnalysisApiEnabled = () => import.meta.env.VITE_JOB_ANALYSIS_API === 'on'

export class JobAnalysisApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status // 0이면 서버에 연결 자체를 못 함
  }
}

// 학번(없으면 비로그인) → 서버 응답 JSON (mocks/jobAnalysis.json과 같은 모양)
export async function getJobAnalysis(studentId) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS)
  const query = studentId ? `?student_id=${encodeURIComponent(studentId)}` : ''
  try {
    const res = await fetch(`${BASE}/job-analysis${query}`, { signal: ctrl.signal, headers: { Accept: 'application/json' } })
    if (!res.ok) throw new JobAnalysisApiError(`HTTP ${res.status}`, res.status)
    return await res.json()
  } catch (e) {
    if (e instanceof JobAnalysisApiError) throw e
    throw new JobAnalysisApiError(e.name === 'AbortError' ? '서버 응답 시간 초과' : '서버에 연결할 수 없음', 0)
  } finally {
    clearTimeout(timer)
  }
}
