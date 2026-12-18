// 데모용 로그인: users.json과 비교만 한다. 실제 서비스에서는 서버 인증으로 바꿔야 한다.
import users from '../../mocks/users.json'

const KEY = 'courseway.studentId'

export function login(studentId, password) {
  const user = users.find((u) => u.studentId === studentId && u.password === password)
  if (user) sessionStorage.setItem(KEY, user.studentId)
  return user ?? null
}

export function currentUser() {
  return users.find((u) => u.studentId === sessionStorage.getItem(KEY)) ?? null
}

export function logout() {
  sessionStorage.removeItem(KEY)
}
