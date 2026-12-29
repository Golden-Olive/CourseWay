// 서버(FastAPI) 호출 공통 함수. 개발 중에는 vite.config.js의 proxy가 /api 요청을 http://localhost:8000 으로 넘긴다.
// 로그인했으면 모든 요청에 Authorization: Bearer <토큰>을 붙이고, 401이 오면 로그인 정보를 지운다 (AUTH_EXPIRED_EVENT)
import { accessToken, expireSession, withAuth } from './session.js'

const BASE = import.meta.env.VITE_API_BASE ?? ''
const TIMEOUT_MS = 4000

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

// GET 요청 후 JSON을 돌려준다. 서버가 꺼져 있거나 시간이 넘으면 ApiError를 던진다.
//   timeout: 서버가 답을 만드는 데 오래 걸리는 요청만 따로 늘린다(ms)
export async function apiGet(path, params = {}, { timeout } = {}) {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')).toString()
  return request(`${path}${qs ? `?${qs}` : ''}`, { headers: { Accept: 'application/json' } }, timeout)
}

// POST·PUT 요청(본문 JSON) 후 JSON을 돌려준다. 본문 없는 응답(204)이면 null. 오류 처리는 apiGet과 같다.
export const apiPost = (path, body) => send('POST', path, body)
export const apiPut = (path, body) => send('PUT', path, body)

async function send(method, path, body) {
  return request(path, {
    method,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

async function request(url, init, timeout = TIMEOUT_MS) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeout)
  try {
    const token = accessToken()
    const res = await fetch(`${BASE}${url}`, { ...init, headers: withAuth(init.headers, token), signal: ctrl.signal })
    if (!res.ok) {
      if (res.status === 401) expireSession(token)   // 토큰 없이 보낸 요청(로그인 실패 등)은 아무것도 안 함
      const body = await res.json().catch(() => null)
      throw new ApiError(body?.detail ?? `HTTP ${res.status}`, res.status)
    }
    return res.status === 204 ? null : await res.json()
  } catch (e) {
    if (e instanceof ApiError) throw e
    throw new ApiError(e.name === 'AbortError' ? '서버 응답 시간 초과' : '서버에 연결할 수 없음', 0)
  } finally {
    clearTimeout(timer)
  }
}
