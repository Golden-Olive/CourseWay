// 역량 도시 장면 (three.js). React와 무관한 순수 장면 코드라 컴포넌트는 생명주기만 맡는다.
// - 3×3 격자 = 직무 역량 9개, 건물 높이 = 내 역량(%)
// - 상태(state): base 보유 역량(파랑) / met 요구 충족(초록) / short 요구 부족(빨강 + 요구 높이 틀) / idle 관련 없음(흐림)
// (참고: competency_city 시작용 코드의 건물·목표 틀·라벨 투영 방식을 이 화면에 맞게 바꿈)
import * as THREE from 'three'

export const CELL = 2.7 // 격자 한 칸
const FOOT = 1.1 // 건물 바닥 한 변
const MAXH = 3.4 // 역량 100%일 때 높이
const MINH = 0.3
const PLINTH = 0.08 // 건물 받침 높이
const ROOF = 0.07 // 옥상 높이

const COLORS = {
  base: 0x6a9dff,
  met: 0x18a96b,
  short: 0xee4040,
  idle: 0xcbd8f5,
  select: 0x0f5be8,
}
const LOOK = {
  base: { color: COLORS.base, opacity: 1, ring: 0, glow: 0, roofLift: 0.45 },
  met: { color: COLORS.met, opacity: 1, ring: 1, glow: 0.55, roofLift: 0.12 },
  short: { color: COLORS.short, opacity: 1, ring: 1, glow: 0.55, roofLift: 0.12 },
  idle: { color: COLORS.idle, opacity: 0.45, ring: 0, glow: 0, roofLift: 0.45 },
}

const heightOf = (percent) => Math.max(MINH, (percent / 100) * MAXH)

// 렌더러 공통 설정 (부드러운 그림자, 색 공간)
export function configureRenderer(renderer) {
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  renderer.toneMapping = THREE.NoToneMapping
}

// ---------- 텍스처 ----------
// 유리 커튼월 한 면: 건물 높이에 맞춰 건물마다 따로 그린다 (늘어나지 않게)
// 흰색은 건물 색 그대로, 회색일수록 어둡게 곱해진다
function glassCanvas(height) {
  const W = 160
  const H = Math.max(48, Math.round((W * height) / FOOT))
  const c = document.createElement('canvas')
  c.width = W
  c.height = H
  const g = c.getContext('2d')

  // 위는 밝고 아래로 갈수록 조금 짙은 유리
  const base = g.createLinearGradient(0, 0, 0, H)
  base.addColorStop(0, '#d3def5')
  base.addColorStop(1, '#a3b6e0')
  g.fillStyle = base
  g.fillRect(0, 0, W, H)

  // 세로 유리 패널 (가로로 5칸): 짙은 띠와 밝은 띠가 번갈아 (작게 보여도 줄무늬가 보이도록 대비를 크게)
  const cols = 5
  const pw = W / cols
  for (let i = 0; i < cols; i++) {
    const band = g.createLinearGradient(i * pw, 0, (i + 1) * pw, 0)
    band.addColorStop(0, 'rgba(70,100,170,0.42)')
    band.addColorStop(0.55, 'rgba(70,100,170,0.12)')
    band.addColorStop(1, 'rgba(70,100,170,0.32)')
    g.fillStyle = band
    g.fillRect(i * pw, 0, pw, H)
  }
  // 세로 멀리언(창틀): 짙은 선 + 오른쪽에 밝은 선
  for (let i = 0; i <= cols; i++) {
    const x = Math.round(i * pw)
    g.fillStyle = '#4a62a6'
    g.fillRect(x - 3, 0, 5, H)
    g.fillStyle = 'rgba(255,255,255,0.75)'
    g.fillRect(x + 2, 0, 2, H)
  }
  // 층 구분선 (옅게)
  const floor = Math.round((W * 0.36) / FOOT)
  g.fillStyle = 'rgba(74,98,166,0.28)'
  for (let y = H - floor; y > 0; y -= floor) g.fillRect(0, y, W, 2)

  // 대각선 빛 반사 (레퍼런스의 유리 반사): 기울어진 띠를 면 전체에 걸쳐 그린다
  const slant = W * 0.9 // 띠가 위로 갈수록 오른쪽으로 밀리는 정도 (높이와 무관하게 같은 각도)
  const streak = (x0, w, a) => {
    g.fillStyle = `rgba(255,255,255,${a})`
    for (let y = 0; y < H; y += W) {
      // 한 면 높이 W(정사각형)마다 같은 기울기로 반복
      g.beginPath()
      g.moveTo(x0, y + W)
      g.lineTo(x0 + w, y + W)
      g.lineTo(x0 + w + slant, y)
      g.lineTo(x0 + slant, y)
      g.closePath()
      g.fill()
    }
  }
  streak(-W * 0.55, W * 0.22, 0.35)
  streak(-W * 0.2, W * 0.07, 0.45)
  streak(W * 0.25, W * 0.14, 0.22)

  // 1층 로비 띠 (조금 짙게)
  g.fillStyle = 'rgba(70,92,140,0.35)'
  g.fillRect(0, H - Math.round(floor * 0.8), W, Math.round(floor * 0.8))
  return c
}

// 옥상: 가장자리 테두리 + 설비 상자
function roofCanvas() {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const g = c.getContext('2d')
  g.fillStyle = '#eef3fc'
  g.fillRect(0, 0, 128, 128)
  g.strokeStyle = '#ffffff'
  g.lineWidth = 10
  g.strokeRect(5, 5, 118, 118)
  g.strokeStyle = '#c3d1ee'
  g.lineWidth = 2
  g.strokeRect(14, 14, 100, 100)
  g.fillStyle = '#d4def3'
  g.fillRect(30, 34, 30, 22)
  g.fillRect(72, 70, 24, 24)
  return c
}

// 바닥에 번지는 빛 (가운데 진하고 가장자리 투명)
function glowCanvas() {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const g = c.getContext('2d')
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64)
  grad.addColorStop(0, 'rgba(255,255,255,1)')
  grad.addColorStop(0.45, 'rgba(255,255,255,0.45)')
  grad.addColorStop(1, 'rgba(255,255,255,0)')
  g.fillStyle = grad
  g.fillRect(0, 0, 128, 128)
  return c
}

function canvasTexture(canvas) {
  const t = new THREE.CanvasTexture(canvas)
  t.colorSpace = THREE.SRGBColorSpace
  t.anisotropy = 4
  return t
}

// ---------- 바닥(도시 판) ----------
function buildGround(group) {
  const size = CELL * 3 + 0.8
  const plate = new THREE.Mesh(new THREE.BoxGeometry(size, 0.22, size), new THREE.MeshStandardMaterial({ color: 0xfbfcff, roughness: 0.95 }))
  plate.position.y = -0.11
  plate.receiveShadow = true
  group.add(plate)
  const edge = new THREE.LineSegments(new THREE.EdgesGeometry(plate.geometry), new THREE.LineBasicMaterial({ color: 0xc9d5ec }))
  edge.position.copy(plate.position)
  group.add(edge)

  // 칸마다 살짝 솟은 블록 (인도)
  const padGeo = new THREE.BoxGeometry(CELL - 0.45, 0.04, CELL - 0.45)
  const padMat = new THREE.MeshStandardMaterial({ color: 0xf1f5fd, roughness: 1 })
  const padEdgeMat = new THREE.LineBasicMaterial({ color: 0xd5def0 })
  const padEdges = new THREE.EdgesGeometry(padGeo)
  for (let r = 0; r < 3; r++) {
    for (let c = 0; c < 3; c++) {
      const pad = new THREE.Mesh(padGeo, padMat)
      pad.position.set((c - 1) * CELL, 0.02, (r - 1) * CELL)
      pad.receiveShadow = true
      group.add(pad)
      const pe = new THREE.LineSegments(padEdges, padEdgeMat)
      pe.position.copy(pad.position)
      group.add(pe)
    }
  }

  // 도로 중앙선 (칸 경계)
  const half = (CELL * 3) / 2
  const pts = []
  for (let i = 0; i <= 3; i++) {
    const p = -half + i * CELL
    pts.push(new THREE.Vector3(p, 0.005, -half), new THREE.Vector3(p, 0.005, half))
    pts.push(new THREE.Vector3(-half, 0.005, p), new THREE.Vector3(half, 0.005, p))
  }
  group.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xbccbeb })))
}

// ---------- 건물 하나 ----------
function buildBuilding(comp, shared) {
  const h = heightOf(comp.level)
  const root = new THREE.Group()
  const [r, c] = comp.grid
  root.position.set((c - 1) * CELL, 0.04, (r - 1) * CELL)

  // 받침
  const plinthMat = new THREE.MeshStandardMaterial({ color: 0xe6ecf8, roughness: 0.8, transparent: true })
  const plinth = new THREE.Mesh(shared.plinthGeo, plinthMat)
  plinth.receiveShadow = true
  root.add(plinth)

  // 유리 몸체 (옆면 4개는 높이에 맞춘 커튼월 텍스처)
  const map = canvasTexture(glassCanvas(h))
  const side = new THREE.MeshStandardMaterial({ map, color: COLORS.base, roughness: 0.22, metalness: 0.08, transparent: true })
  const roofMat = new THREE.MeshStandardMaterial({ map: shared.roofTex, color: COLORS.base, roughness: 0.6, transparent: true })
  const body = new THREE.Mesh(shared.bodyGeo, [side, side, roofMat, side, side, side])
  body.scale.y = h
  body.position.y = PLINTH
  body.castShadow = true
  body.userData.id = comp.id
  root.add(body)

  // 유리 모서리 하이라이트 (흰 선)
  const edgeMat = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7 })
  const edges = new THREE.LineSegments(shared.bodyEdges, edgeMat)
  edges.scale.y = h
  edges.position.y = PLINTH
  root.add(edges)

  // 옥상 난간
  const parapet = new THREE.Mesh(shared.roofGeo, roofMat)
  parapet.position.y = PLINTH + h
  parapet.castShadow = true
  root.add(parapet)

  // 출입문 + 차양
  const doorMat = new THREE.MeshStandardMaterial({ color: 0x1b2747, roughness: 0.4, transparent: true })
  const door = new THREE.Mesh(shared.doorGeo, doorMat)
  door.position.set(0.22, PLINTH + 0.13, FOOT / 2 + 0.006)
  root.add(door)
  const awning = new THREE.Mesh(shared.awningGeo, doorMat)
  awning.position.set(0.22, PLINTH + 0.28, FOOT / 2 + 0.05)
  root.add(awning)

  // 요구 높이 틀 (부족할 때만 보임)
  const frameMat = new THREE.LineBasicMaterial({ color: COLORS.short, transparent: true, opacity: 0 })
  const fillMat = new THREE.MeshBasicMaterial({ color: COLORS.short, transparent: true, opacity: 0, depthWrite: false })
  const frame = new THREE.Group()
  frame.add(new THREE.LineSegments(shared.frameEdges, frameMat))
  frame.add(new THREE.Mesh(shared.frameGeo, fillMat))
  frame.position.y = PLINTH
  frame.scale.y = 0.001
  root.add(frame)

  // 바닥 링 + 빛
  const ringMat = new THREE.MeshBasicMaterial({ color: COLORS.base, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false })
  const ring = new THREE.Mesh(shared.ringGeo, ringMat)
  ring.rotation.x = -Math.PI / 2
  ring.position.y = 0.012
  root.add(ring)
  const glowMat = new THREE.MeshBasicMaterial({ map: shared.glowTex, color: COLORS.base, transparent: true, opacity: 0, depthWrite: false })
  const glow = new THREE.Mesh(shared.glowGeo, glowMat)
  glow.rotation.x = -Math.PI / 2
  glow.position.y = 0.008
  root.add(glow)

  return {
    id: comp.id,
    name: comp.name,
    height: h,
    root,
    body,
    parapet,
    fadeMats: [side, roofMat, doorMat, plinthMat],
    mats: { side, roofMat, edgeMat, frameMat, fillMat, ringMat, glowMat },
    frame,
    labelY: PLINTH + h + ROOF,
  }
}

// ---------- 장면 ----------
export function createCityScene(competencies) {
  const scene = new THREE.Scene()
  scene.add(new THREE.HemisphereLight(0xffffff, 0xdbe4f6, 1.7))
  // 그림자를 만드는 해: 오른쪽 아래로 그림자가 지도록
  const sun = new THREE.DirectionalLight(0xffffff, 1.6)
  sun.position.set(-6, 10, 5)
  sun.castShadow = true
  sun.shadow.mapSize.set(2048, 2048)
  Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, near: 1, far: 40 })
  sun.shadow.radius = 4
  sun.shadow.bias = -0.0008
  scene.add(sun)
  // 정면을 밝혀 주는 보조광
  const fill = new THREE.DirectionalLight(0xe6eeff, 0.7)
  fill.position.set(9, 4, -2)
  scene.add(fill)

  const city = new THREE.Group()
  scene.add(city)
  buildGround(city)

  const bodyGeo = new THREE.BoxGeometry(FOOT, 1, FOOT).translate(0, 0.5, 0)
  const frameGeo = new THREE.BoxGeometry(FOOT + 0.16, 1, FOOT + 0.16).translate(0, 0.5, 0)
  const shared = {
    bodyGeo,
    bodyEdges: new THREE.EdgesGeometry(bodyGeo),
    frameGeo,
    frameEdges: new THREE.EdgesGeometry(frameGeo),
    plinthGeo: new THREE.BoxGeometry(FOOT + 0.22, PLINTH, FOOT + 0.22).translate(0, PLINTH / 2, 0),
    roofGeo: new THREE.BoxGeometry(FOOT + 0.04, ROOF, FOOT + 0.04).translate(0, ROOF / 2, 0),
    doorGeo: new THREE.BoxGeometry(0.24, 0.26, 0.01),
    awningGeo: new THREE.BoxGeometry(0.36, 0.025, 0.1),
    ringGeo: new THREE.RingGeometry(FOOT * 0.95, FOOT * 1.01, 64),
    glowGeo: new THREE.PlaneGeometry(FOOT * 2.8, FOOT * 2.8),
    roofTex: canvasTexture(roofCanvas()),
    glowTex: canvasTexture(glowCanvas()),
  }

  const buildings = competencies.map((comp) => buildBuilding(comp, shared))
  buildings.forEach((b) => city.add(b.root))
  const bodies = buildings.map((b) => b.body)

  const tint = new THREE.Color()
  const white = new THREE.Color(0xffffff)

  // states: { [id]: { state, required } }, selectedId: 클릭한 건물, k: 0~1 보간 비율(1이면 바로 바뀜)
  function update(states, selectedId, k) {
    buildings.forEach((b) => {
      const s = states?.[b.id] ?? { state: 'base', required: null }
      const look = LOOK[s.state] ?? LOOK.base
      const selected = b.id === selectedId

      tint.setHex(look.color)
      b.mats.side.color.lerp(tint, k)
      // 옥상은 건물 색보다 조금만 밝게 (강조색일 때는 거의 같은 색이라 튀지 않게)
      b.mats.roofMat.color.lerp(tint.clone().lerp(white, look.roofLift), k)
      // 유리가 너무 어둡지 않게 살짝 스스로 빛나게 (선택하면 조금 더)
      b.mats.side.emissive.copy(b.mats.side.color).multiplyScalar(selected ? 0.38 : 0.2)
      b.fadeMats.forEach((m) => {
        m.opacity += (look.opacity - m.opacity) * k
        m.depthWrite = m.opacity > 0.9
      })
      b.mats.edgeMat.opacity = 0.75 * b.mats.side.opacity
      b.body.castShadow = b.parapet.castShadow = b.mats.side.opacity > 0.8

      // 링·빛: 상태 색, 선택만 했으면 파란 링
      const ringTarget = selected ? 1 : look.ring
      tint.setHex(look.ring ? look.color : COLORS.select)
      b.mats.ringMat.color.lerp(tint, k)
      b.mats.glowMat.color.lerp(tint, k)
      b.mats.ringMat.opacity += (ringTarget * 0.9 - b.mats.ringMat.opacity) * k
      b.mats.glowMat.opacity += ((selected ? Math.max(0.35, look.glow) : look.glow) - b.mats.glowMat.opacity) * k

      // 요구 높이 틀: 부족할 때 요구 높이까지
      const short = s.state === 'short' && s.required != null
      const target = short ? heightOf(s.required) + ROOF : 0.001
      b.frame.scale.y += (target - b.frame.scale.y) * k
      b.mats.frameMat.opacity += ((short ? 0.85 : 0) - b.mats.frameMat.opacity) * k
      b.mats.fillMat.opacity += ((short ? 0.12 : 0) - b.mats.fillMat.opacity) * k
      b.labelY = PLINTH + Math.max(b.height + ROOF, b.frame.scale.y)
    })
  }

  function dispose() {
    scene.traverse((o) => {
      o.geometry?.dispose()
      const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : []
      mats.forEach((m) => {
        m.map?.dispose()
        m.dispose()
      })
    })
    sun.shadow.map?.dispose()
  }

  return { scene, city, buildings, bodies, update, dispose }
}
