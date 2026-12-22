// 역량 도시 조작: 드래그로 돌리기, 휠로 확대/축소, 클릭으로 건물 고르기
// 카메라는 가운데(target)를 바라보며 구면 좌표(theta, phi)로 움직이는 직교 카메라다.
import * as THREE from 'three'

export const DEFAULT = { theta: Math.PI / 4, phi: 0.98, zoom: 1 } // 처음 보는 각도 (아이소메트릭)
const PHI_MIN = 0.35 // 거의 위에서 내려다보기
const PHI_MAX = 1.3 // 거의 옆에서 보기
const ZOOM_MIN = 0.7
const ZOOM_MAX = 2.2
export const RADIUS = 40
const CLICK_SLOP = 5 // 이만큼(px) 안 움직였으면 클릭으로 본다

export function createCityControls({ element, camera, target, onPick, onHover }) {
  const goal = { ...DEFAULT }
  const cur = { ...DEFAULT }
  let drag = null
  const ndc = new THREE.Vector2()

  const toNdc = (e) => {
    const r = element.getBoundingClientRect()
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1)
    return ndc
  }

  const onDown = (e) => {
    // 도시 위에 얹은 버튼(시점 초기화 등)은 드래그로 가로채지 않는다
    if (e.button !== 0 || e.target.closest('button')) return
    drag = { x: e.clientX, y: e.clientY, theta: goal.theta, phi: goal.phi, moved: false }
    element.setPointerCapture(e.pointerId)
    element.classList.add('is-dragging')
  }
  const onMove = (e) => {
    if (!drag) {
      onHover?.(toNdc(e))
      return
    }
    const dx = e.clientX - drag.x
    const dy = e.clientY - drag.y
    if (Math.abs(dx) + Math.abs(dy) > CLICK_SLOP) drag.moved = true
    goal.theta = drag.theta - dx * 0.008
    goal.phi = THREE.MathUtils.clamp(drag.phi - dy * 0.006, PHI_MIN, PHI_MAX)
  }
  const onUp = (e) => {
    if (drag && !drag.moved) onPick?.(toNdc(e))
    drag = null
    element.classList.remove('is-dragging')
  }
  const onCancel = () => {
    drag = null
    element.classList.remove('is-dragging')
  }
  const onWheel = (e) => {
    e.preventDefault() // 도시 위에서는 페이지가 스크롤되지 않게
    goal.zoom = THREE.MathUtils.clamp(goal.zoom * Math.exp(-e.deltaY * 0.0012), ZOOM_MIN, ZOOM_MAX)
  }

  element.addEventListener('pointerdown', onDown)
  element.addEventListener('pointermove', onMove)
  element.addEventListener('pointerup', onUp)
  element.addEventListener('pointercancel', onCancel)
  element.addEventListener('wheel', onWheel, { passive: false })

  const spherical = new THREE.Spherical()
  // 매 프레임 호출. k: 0~1 보간 비율
  function update(k) {
    cur.theta += (goal.theta - cur.theta) * k
    cur.phi += (goal.phi - cur.phi) * k
    cur.zoom += (goal.zoom - cur.zoom) * k
    spherical.set(RADIUS, cur.phi, cur.theta)
    camera.position.setFromSpherical(spherical).add(target)
    camera.lookAt(target)
    if (camera.zoom !== cur.zoom) {
      camera.zoom = cur.zoom
      camera.updateProjectionMatrix()
    }
  }

  function reset() {
    Object.assign(goal, DEFAULT)
  }

  function dispose() {
    element.removeEventListener('pointerdown', onDown)
    element.removeEventListener('pointermove', onMove)
    element.removeEventListener('pointerup', onUp)
    element.removeEventListener('pointercancel', onCancel)
    element.removeEventListener('wheel', onWheel)
  }

  return { update, reset, dispose }
}
