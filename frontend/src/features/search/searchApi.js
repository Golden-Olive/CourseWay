// 검색 서버(FastAPI POST /search) 호출. 검색 기능 전용이라 shared/api/client.js와 따로 둔다.
// - 서버 주소: .env의 VITE_SEARCH_API (없으면 http://localhost:8000)
//   백엔드 CORS가 http://localhost:5173 을 허용하므로 vite proxy 없이 바로 부른다.
// - LLM을 부르므로 제한 시간을 넉넉히 둔다.
const BASE = import.meta.env.VITE_SEARCH_API ?? 'http://localhost:8000'
const TIMEOUT_MS = 30000

export class SearchApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status // 0이면 서버에 연결 자체를 못 함
  }
}

// 질문 + 이전 응답의 context → 서버 응답 JSON
export async function postSearch(question, context) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS)
  try {
    const res = await fetch(`${BASE}/search`, {
      method: 'POST',
      signal: ctrl.signal,
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(context ? { question, context } : { question }),
    })
    if (!res.ok) {
      const body = await res.json().catch(() => null)
      const detail = typeof body?.detail === 'string' ? body.detail : `HTTP ${res.status}`
      throw new SearchApiError(detail, res.status)
    }
    return await res.json()
  } catch (e) {
    if (e instanceof SearchApiError) throw e
    throw new SearchApiError(e.name === 'AbortError' ? '서버 응답 시간 초과' : '서버에 연결할 수 없음', 0)
  } finally {
    clearTimeout(timer)
  }
}
