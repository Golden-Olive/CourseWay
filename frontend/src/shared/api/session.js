// 로그인 정보(sessionStorage) 읽기·쓰기. client.js와 authService.js가 같이 쓴다 (서로 import하는 순환을 피하려고 따로 둠)
// - 저장 값: POST /students/login 응답 그대로 (학생 정보 + accessToken)
// - 토큰 없는 예전 로그인 정보는 로그아웃 상태로 본다
const KEY = 'courseway.user'

// 로그인이 필요한 요청이 401(토큰 만료·위조)을 받으면 이 이벤트로 App에 알린다
export const AUTH_EXPIRED_EVENT = 'courseway:auth-expired'

export function readUser() {
  try {
    const user = JSON.parse(sessionStorage.getItem(KEY))
    return user?.accessToken ? user : null
  } catch {
    return null
  }
}

export function saveUser(user) {
  sessionStorage.setItem(KEY, JSON.stringify(user))
}

export function clearUser() {
  sessionStorage.removeItem(KEY)
}

export function accessToken() {
  return readUser()?.accessToken ?? null
}

// 다시 받은 토큰으로 바꾼다. 그 사이 로그아웃했거나 다른 토큰으로 바뀌었으면 그대로 두고 false
export function replaceToken(oldToken, { accessToken, expiresIn }) {
  const user = readUser()
  if (user?.accessToken !== oldToken) return false
  saveUser({ ...user, accessToken, expiresIn })
  return true
}

// token: 401을 받은 요청이 보낸 토큰. 그 사이 다시 로그인해서 토큰이 바뀌었으면 새 로그인은 지우지 않는다
export function expireSession(token) {
  if (!token || token !== accessToken()) return
  clearUser()
  window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT))
}

// 토큰이 있으면 Authorization 헤더를 더한 헤더 객체
export function withAuth(headers = {}, token = accessToken()) {
  return token ? { ...headers, Authorization: `Bearer ${token}` } : headers
}
