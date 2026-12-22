// 로그인: 서버(POST /students/login)가 DB의 비밀번호 해시로 확인하고 JWT 접근 토큰(accessToken)을 준다.
// 가상 학생의 초기 비밀번호는 test1234. 받은 사용자 정보와 토큰은 새로고침해도 유지되도록 sessionStorage에 저장한다.
// 저장된 토큰은 shared/api/client.js와 직무분석 API가 Authorization 헤더로 붙인다.
import { apiPost, ApiError } from '../../shared/api/client.js'
import { clearUser, readUser, saveUser } from '../../shared/api/session.js'

// 성공하면 사용자 객체, 학번·비밀번호가 틀리면 null. 서버가 꺼져 있는 등 다른 오류는 ApiError를 던진다.
export async function login(studentId, password) {
  try {
    const user = await apiPost('/api/students/login', { studentId, password })
    saveUser(user)
    return user
  } catch (e) {
    if (e instanceof ApiError && (e.status === 401 || e.status === 422)) return null
    throw e
  }
}

// 저장된 사용자 (토큰이 없거나 형식이 틀리면 null → 다시 로그인)
export function currentUser() {
  return readUser()
}

export function logout() {
  clearUser()
}
