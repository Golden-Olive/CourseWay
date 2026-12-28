// 로그인 유지: 쓰는 동안은 토큰을 30분마다 새로 받고, 화면 조작이 오래 없으면 로그아웃한다.
// - 무동작 시간은 여기에 적지 않고 서버가 준 토큰 유효 시간(expiresIn, 초)을 쓴다 → 바꿀 때는 backend/.env의 JWT_EXPIRE_MINUTES만 고친다
// - 토큰을 받은 뒤 조작이 없었으면 새로 받지 않는다 (자리를 비운 동안은 연장하지 않음)
// - 시각은 sessionStorage에 둔다: 새로고침해도 이어지고, 창을 닫으면 토큰과 함께 지워진다
import { apiPost } from '../../shared/api/client.js'
import { expireSession, readUser, replaceToken } from '../../shared/api/session.js'

const KEY = 'courseway.activity'
const REFRESH_MS = 30 * 60_000
const CHECK_MS = 60_000
const ACTION_GAP_MS = 1000 // 스크롤처럼 몰려오는 조작은 1초에 한 번만 적는다
const ACTIONS = ['pointerdown', 'keydown', 'wheel', 'touchmove']

const save = (times) => sessionStorage.setItem(KEY, JSON.stringify(times))

// { token, tokenAt: 토큰을 받은 시각, lastActive: 마지막 조작 시각 }. 토큰이 바뀌었으면(새 로그인) 지금부터 다시 센다
function readTimes(token) {
  try {
    const times = JSON.parse(sessionStorage.getItem(KEY))
    if (times?.token === token) return times
  } catch {
    // 저장값이 깨졌으면 지금부터 다시 센다
  }
  const times = { token, tokenAt: Date.now(), lastActive: Date.now() }
  save(times)
  return times
}

let refreshing = false
async function refresh(token) {
  if (refreshing) return
  refreshing = true
  try {
    const res = await apiPost('/api/students/token/refresh', {})
    const { lastActive } = readTimes(token)
    // 기다리는 사이 로그아웃했거나 다시 로그인했으면 새 토큰을 버린다
    if (replaceToken(token, res)) save({ token: res.accessToken, tokenAt: Date.now(), lastActive })
  } catch (e) {
    console.info('[api] 토큰을 새로 받지 못함:', e.message) // 401이면 client.js가 로그아웃시키고, 그 밖에는 다음 확인 때 다시 한다
  } finally {
    refreshing = false
  }
}

// 무동작 시간이 지났으면 로그아웃, 토큰이 오래됐으면 새로 받는다. acted: 방금 화면을 조작했는가
function check(acted) {
  const user = readUser()
  if (!user) return
  const token = user.accessToken
  const limit = user.expiresIn * 1000
  const now = Date.now()
  const times = readTimes(token)
  if (now - times.lastActive >= limit) return expireSession(token) // 절전에서 깨어난 뒤의 첫 조작도 먼저 여기서 걸린다
  if (acted) {
    times.lastActive = now
    save(times)
  }
  const every = Math.min(REFRESH_MS, limit / 2) // 유효 시간을 아주 짧게 잡아도 쓰는 중에 만료되지 않게
  if (now - times.tokenAt >= every && times.lastActive > times.tokenAt) refresh(token)
}

// 로그인한 동안 켜 둔다. 돌려주는 함수를 부르면 멈춘다
export function keepSession() {
  let last = 0
  const onAction = () => {
    if (Date.now() - last < ACTION_GAP_MS) return
    last = Date.now()
    check(true)
  }
  const onCheck = () => check(false)
  const options = { capture: true, passive: true }
  onCheck()
  const timer = setInterval(onCheck, CHECK_MS)
  ACTIONS.forEach((type) => window.addEventListener(type, onAction, options))
  document.addEventListener('visibilitychange', onCheck)
  return () => {
    clearInterval(timer)
    ACTIONS.forEach((type) => window.removeEventListener(type, onAction, options))
    document.removeEventListener('visibilitychange', onCheck)
  }
}
