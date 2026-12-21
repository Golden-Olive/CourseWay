// 데모용 로그인: 서버(POST /students/login)가 backend/input/students_fake.json의 가상 학생과 비교한다.
// 비밀번호는 모든 학생이 test1234. 받은 사용자 정보는 새로고침해도 유지되도록 sessionStorage에 저장한다.
import { apiPost, ApiError } from '../../shared/api/client.js'

const KEY = 'courseway.user'

// 성공하면 사용자 객체, 학번·비밀번호가 틀리면 null. 서버가 꺼져 있는 등 다른 오류는 ApiError를 던진다.
export async function login(studentId, password) {
  try {
    const user = await apiPost('/api/students/login', { studentId, password })
    sessionStorage.setItem(KEY, JSON.stringify(user))
    return user
  } catch (e) {
    if (e instanceof ApiError && (e.status === 401 || e.status === 422)) return null
    throw e
  }
}

export function currentUser() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY)) ?? null
  } catch {
    return null
  }
}

export function logout() {
  sessionStorage.removeItem(KEY)
}
