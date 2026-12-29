// 역량분석 서버(FastAPI POST /students/job-analysis) 호출. 직무분석 기능 전용이라 다른 기능의 api 파일과 따로 둔다.
// - 서버 주소: VITE_SEARCH_API와 같은 백엔드 (없으면 /api → vite proxy가 8000으로 넘김)
// - 로그인 토큰을 Authorization 헤더로 보냄 (없으면 401, 다른 학생 학번이면 403)
import { accessToken, expireSession, withAuth } from '../../shared/api/session.js'

const BASE = import.meta.env.VITE_SEARCH_API ?? '/api' // vite proxy를 거쳐 8000으로
const TIMEOUT_MS = 10000

export class JobAnalysisApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status // 0이면 서버에 연결 자체를 못 함
  }
}

// 학번 → 서버 응답 JSON (mocks/jobAnalysis.json과 같은 모양). 학번은 주소에 드러나지 않게 본문으로 보낸다
export async function postJobAnalysis(studentId) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS)
  const token = accessToken()
  try {
    const res = await fetch(`${BASE}/students/job-analysis`, {
      method: 'POST',
      signal: ctrl.signal,
      headers: withAuth({ 'Content-Type': 'application/json', Accept: 'application/json' }, token),
      body: JSON.stringify({ studentId }),
    })
    if (!res.ok) {
      if (res.status === 401) expireSession(token)
      const body = await res.json().catch(() => null)
      const detail = typeof body?.detail === 'string' ? body.detail : `HTTP ${res.status}`
      throw new JobAnalysisApiError(detail, res.status)
    }
    return await res.json()
  } catch (e) {
    if (e instanceof JobAnalysisApiError) throw e
    throw new JobAnalysisApiError(e.name === 'AbortError' ? '서버 응답 시간 초과' : '서버에 연결할 수 없음', 0)
  } finally {
    clearTimeout(timer)
  }
}
