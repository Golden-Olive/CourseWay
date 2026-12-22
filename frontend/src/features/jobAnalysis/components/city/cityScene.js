// 역량 도시 장면 (three.js). React와 무관한 순수 장면 코드라 컴포넌트는 생명주기만 맡는다.
// - 3×3 격자 = 직무 역량 9개, 건물 높이 = 내 역량(%). 블록 사이 도로에 차선·횡단보도·가로등·가로수·자동차
// - 상태(state): base 보유 역량(파랑) / met 요구 충족(청록) / short 요구 부족(분홍 + 요구 높이 틀) / idle 관련 없음(흐림)
// (참고: competency_city 시작용 코드의 건물·목표 틀·라벨 투영 방식을 이 화면에 맞게 바꿈)
import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'

export const CELL = 2.7 // 격자 한 칸
const FOOT = 1.0 // 건물 바닥 한 변 (가늘게 해서 덜 뭉툭해 보이게)
const MAXH = 3.4 // 역량 100%일 때 높이
const MINH = 0.3
const PLINTH = 0.08 // 건물 받침 높이
const ROOF = 0.07 // 옥상 높이

const COLORS = {
  // 상상로드 팔레트(보유=메인 파랑, 충족=2트랙 청록, 부족=교필 분홍). 유리 질감·조명 아래서 어두워 보이지 않게 조금씩 밝힌 값
  base: 0x7ea4f0,
  met: 0x1fb5a6,
  short: 0xe8559f,
  idle: 0xcbd8f5,
  select: 0x0f5be8,
}
const LOOK = {
  // 유리라 살짝 비친다(opacity 0.93)
  base: { color: COLORS.base, opacity: 0.93, ring: 0, glow: 0, roofLift: 0.45 },
  met: { color: COLORS.met, opacity: 0.93, ring: 1, glow: 0.55, roofLift: 0.12 },
  short: { color: COLORS.short, opacity: 0.93, ring: 1, glow: 0.55, roofLift: 0.12 },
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
// 사무실 건물 외벽 한 면: 층마다 흰 띠(스팬드럴) + 짙은 유리창 줄, 1층은 높은 로비 유리
// 건물 높이에 맞춰 건물마다 따로 그린다 (늘어나지 않게). 흰색은 건물 색 그대로, 짙을수록 어둡게 곱해진다
function glassCanvas(height) {
  const W = 192
  const H = Math.max(64, Math.round((W * height) / FOOT))
  const c = document.createElement('canvas')
  c.width = W
  c.height = H
  const g = c.getContext('2d')

  g.fillStyle = '#ffffff'
  g.fillRect(0, 0, W, H)

  const floor = Math.round((W * 0.19) / FOOT) // 한 층 높이(px)
  const lobby = Math.round(floor * 1.35)
  const margin = Math.round(W * 0.06) // 모서리 기둥
  const cols = 4 // 한 층의 창 수
  const gap = 3 // 창 사이 멀리언
  const winW = (W - margin * 2 - gap * (cols - 1)) / cols

  // 위층: 창은 위가 조금 밝고 아래가 짙은 유리, 군데군데 불 켜진 창
  let seed = Math.round(height * 1000)
  const rnd = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280)
  for (let y = H - lobby - floor, row = 0; y > -floor; y -= floor, row++) {
    const top = y + Math.round(floor * 0.22)
    const h = Math.round(floor * 0.66)
    for (let i = 0; i < cols; i++) {
      const x = margin + i * (winW + gap)
      const grad = g.createLinearGradient(0, top, 0, top + h)
      // 유리창: 위는 하늘이 비친 밝은 색, 아래로 짙어진다
      grad.addColorStop(0, '#e4ecfa')
      grad.addColorStop(0.45, '#b3c2e0')
      grad.addColorStop(1, '#8496c2')
      g.fillStyle = grad
      g.fillRect(x, top, winW, h)
      if (rnd() < 0.18) {
        g.fillStyle = 'rgba(255,246,220,0.85)'
        g.fillRect(x + 2, top + 2, winW - 4, h - 4)
      }
      // 창 위쪽 반사
      g.fillStyle = 'rgba(255,255,255,0.35)'
      g.fillRect(x, top, winW, Math.max(2, Math.round(h * 0.18)))
    }
  }

  // 유리 반사: 기울어진 넓은 띠 하나 + 가는 띠 둘이 창과 띠를 가로질러 비친다
  const slant = W * 0.9
  const streak = (x0, w, a) => {
    g.fillStyle = `rgba(255,255,255,${a})`
    for (let y = 0; y < H; y += W) {
      g.beginPath()
      g.moveTo(x0, y + W)
      g.lineTo(x0 + w, y + W)
      g.lineTo(x0 + w + slant, y)
      g.lineTo(x0 + slant, y)
      g.closePath()
      g.fill()
    }
  }
  streak(-W * 0.55, W * 0.24, 0.22)
  streak(-W * 0.22, W * 0.06, 0.32)
  streak(W * 0.12, W * 0.03, 0.22)

  // 1층 로비: 높은 유리 + 가운데 출입문
  const ly = H - lobby + Math.round(lobby * 0.12)
  const lh = lobby - Math.round(lobby * 0.12)
  g.fillStyle = '#9fb0d4'
  g.fillRect(margin, ly, W - margin * 2, lh)
  g.fillStyle = 'rgba(255,255,255,0.7)'
  for (let i = 1; i < 6; i++) g.fillRect(margin + ((W - margin * 2) * i) / 6 - 1, ly, 2, lh)
  g.fillStyle = 'rgba(255,248,226,0.9)' // 불 켜진 출입문
  g.fillRect(W / 2 - winW * 0.45, ly + lh * 0.25, winW * 0.9, lh * 0.75)
  // 로비 위 캐노피 선
  g.fillStyle = '#ffffff'
  g.fillRect(0, ly - 3, W, 3)
  return c
}

// 옥상: 가장자리 테두리 + 설비 상자
function roofCanvas() {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const g = c.getContext('2d')
  g.fillStyle = '#f3f6fd'
  g.fillRect(0, 0, 128, 128)
  g.strokeStyle = '#ffffff'
  g.lineWidth = 6
  g.strokeRect(3, 3, 122, 122)
  g.strokeStyle = '#d8e1f2'
  g.lineWidth = 1
  g.strokeRect(10, 10, 108, 108)
  g.fillStyle = '#e3eaf7'
  g.fillRect(34, 38, 22, 16)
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

// ---------- 바닥(도시 판): 블록(인도) + 도로(차선·횡단보도) + 가로등·가로수·자동차 ----------
const BLOCK = CELL - 0.9 // 블록 한 변 (나머지가 도로)
const ROAD_Y = 0.005

function warmGlowCanvas() {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const g = c.getContext('2d')
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64)
  grad.addColorStop(0, 'rgba(255,246,214,1)')
  grad.addColorStop(0.4, 'rgba(255,238,190,0.75)')
  grad.addColorStop(1, 'rgba(255,238,190,0)')
  g.fillStyle = grad
  g.fillRect(0, 0, 128, 128)
  return c
}

// 원형 무대: 도시 판 아래 납작한 두 겹 원판 (안쪽 조금 진하게, 바깥은 옅게 번지며 사라짐)
// 빈 배경을 채우고 시선을 가운데 도시로 모은다. 텍스처 한 장을 바닥에 깐다
function stageCanvas() {
  const c = document.createElement('canvas')
  c.width = c.height = 512
  const g = c.getContext('2d')
  const m = 256
  // 바깥 고리: 옅은 하늘색, 끝은 투명하게
  const outer = g.createRadialGradient(m, m, 0, m, m, m)
  outer.addColorStop(0, 'rgba(232,239,251,1)')
  outer.addColorStop(0.88, 'rgba(232,239,251,1)')
  outer.addColorStop(1, 'rgba(232,239,251,0)')
  g.fillStyle = outer
  g.fillRect(0, 0, 512, 512)
  // 안쪽 원판: 한 단계 진하게, 가장자리만 살짝 풀어서
  const inner = g.createRadialGradient(m, m, 0, m, m, m * 0.8)
  inner.addColorStop(0, 'rgba(214,225,244,1)')
  inner.addColorStop(0.94, 'rgba(219,229,246,1)')
  inner.addColorStop(1, 'rgba(219,229,246,0)')
  g.fillStyle = inner
  g.beginPath()
  g.arc(m, m, m * 0.8, 0, Math.PI * 2)
  g.fill()
  return c
}

function buildStage(group) {
  const R = 8.4 // 바깥 고리 반지름 (안쪽 원판은 그 80%, 도시 판 모서리와 비슷). 카드 양옆에서 잘려도 된다
  const stage = new THREE.Mesh(
    new THREE.PlaneGeometry(R * 2, R * 2),
    new THREE.MeshBasicMaterial({ map: canvasTexture(stageCanvas()), transparent: true, depthWrite: false }),
  )
  stage.rotation.x = -Math.PI / 2
  stage.position.y = -0.235
  group.add(stage)
}

function buildGround(group) {
  buildStage(group)
  const size = CELL * 3 + 1.0
  const half = size / 2
  const flat = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 1, ...extra })

  // 판 = 도로(아스팔트는 옅은 회청색: 가로등 빛이 비친 곳이 밝게 보이도록 조금 어둡게)
  const plate = new THREE.Mesh(new THREE.BoxGeometry(size, 0.22, size), flat(0xa9b5ca))
  plate.position.y = -0.11
  plate.receiveShadow = true
  group.add(plate)
  const edge = new THREE.LineSegments(new THREE.EdgesGeometry(plate.geometry), new THREE.LineBasicMaterial({ color: 0x8e9bb3 }))
  edge.position.copy(plate.position)
  group.add(edge)

  // 블록(인도): 살짝 솟은 흰 판 + 연석 선
  const padGeo = new THREE.BoxGeometry(BLOCK, 0.06, BLOCK)
  const padMat = flat(0xf8faff)
  const padEdges = new THREE.EdgesGeometry(padGeo)
  const padEdgeMat = new THREE.LineBasicMaterial({ color: 0xb3bed2 })
  const lawnGeo = new THREE.PlaneGeometry(BLOCK - 0.3, BLOCK - 0.3)
  const lawnMat = flat(0xe1f0e7) // 블록 안쪽은 옅은 잔디색
  for (let r = 0; r < 3; r++) {
    for (let c = 0; c < 3; c++) {
      const pad = new THREE.Mesh(padGeo, padMat)
      pad.position.set((c - 1) * CELL, 0.03, (r - 1) * CELL)
      pad.receiveShadow = true
      group.add(pad)
      const pe = new THREE.LineSegments(padEdges, padEdgeMat)
      pe.position.copy(pad.position)
      group.add(pe)
      const lawn = new THREE.Mesh(lawnGeo, lawnMat)
      lawn.rotation.x = -Math.PI / 2
      lawn.position.set(pad.position.x, 0.061, pad.position.z)
      lawn.receiveShadow = true
      group.add(lawn)
    }
  }

  // 도로 중앙 점선 차선 + 교차로 횡단보도
  const dashGeo = new THREE.PlaneGeometry(0.22, 0.035)
  const dashMat = new THREE.MeshBasicMaterial({ color: 0xffffff })
  const dash = (x, z, alongX) => {
    const m = new THREE.Mesh(dashGeo, dashMat)
    m.rotation.x = -Math.PI / 2
    if (!alongX) m.rotation.z = Math.PI / 2
    m.position.set(x, ROAD_Y, z)
    group.add(m)
  }
  const inner = [-CELL / 2, CELL / 2]
  inner.forEach((p) => {
    for (let t = -half + 0.3; t < half - 0.2; t += 0.42) {
      if (inner.some((q) => Math.abs(t - q) < 0.55)) continue // 교차로 안은 비운다
      dash(t, p, true)
      dash(p, t, false)
    }
  })
  const stripeGeo = new THREE.PlaneGeometry(0.06, 0.3)
  inner.forEach((x) => {
    inner.forEach((z) => {
      for (let k = -2; k <= 2; k++) {
        // 교차로 네 방향 횡단보도
        ;[
          [x + k * 0.11, z - 0.6, 0],
          [x + k * 0.11, z + 0.6, 0],
          [x - 0.6, z + k * 0.11, Math.PI / 2],
          [x + 0.6, z + k * 0.11, Math.PI / 2],
        ].forEach(([px, pz, rot]) => {
          const m = new THREE.Mesh(stripeGeo, dashMat)
          m.rotation.x = -Math.PI / 2
          m.rotation.z = rot
          m.position.set(px, ROAD_Y, pz)
          group.add(m)
        })
      }
    })
  })

  // 가로등: 블록 모서리마다 하나씩, 도로 쪽으로 팔을 뻗고 아래 도로를 따뜻하게 비춘다
  const poleMat = flat(0x5f6b85, { roughness: 0.5, metalness: 0.3 })
  const poleGeo = new THREE.CylinderGeometry(0.018, 0.024, 0.62, 8).translate(0, 0.31, 0)
  const armGeo = new THREE.BoxGeometry(0.2, 0.018, 0.018).translate(0.1, 0, 0)
  const headGeo = new THREE.BoxGeometry(0.11, 0.03, 0.06)
  const headMat = new THREE.MeshBasicMaterial({ color: 0xffe39a })
  const poolTex = canvasTexture(warmGlowCanvas())
  const poolMat = new THREE.MeshBasicMaterial({ map: poolTex, transparent: true, opacity: 1, depthWrite: false })
  const poolGeo = new THREE.PlaneGeometry(1.35, 1.35)
  const e = BLOCK / 2 - 0.08
  for (let r = 0; r < 3; r++) {
    for (let c = 0; c < 3; c++) {
      const cx = (c - 1) * CELL
      const cz = (r - 1) * CELL
      ;[[1, 1], [-1, -1]].forEach(([sx, sz], idx) => {
        const lamp = new THREE.Group()
        lamp.position.set(cx + sx * e, 0.06, cz + sz * e)
        // 팔은 가까운 도로(블록 바깥) 쪽으로
        lamp.rotation.y = idx === 0 ? -Math.PI / 4 : (Math.PI * 3) / 4
        const pole = new THREE.Mesh(poleGeo, poleMat)
        pole.castShadow = true
        lamp.add(pole)
        const arm = new THREE.Mesh(armGeo, poleMat)
        arm.position.y = 0.61
        lamp.add(arm)
        const head = new THREE.Mesh(headGeo, headMat)
        head.position.set(0.2, 0.6, 0)
        lamp.add(head)
        group.add(lamp)
        // 바닥에 번지는 빛 (머리 바로 아래)
        const pool = new THREE.Mesh(poolGeo, poolMat)
        pool.rotation.x = -Math.PI / 2
        const hx = Math.cos(-lamp.rotation.y) * 0.2
        const hz = Math.sin(-lamp.rotation.y) * 0.2
        pool.position.set(lamp.position.x + hx, ROAD_Y + 0.002, lamp.position.z + hz)
        group.add(pool)
      })
    }
  }

  // 가로수: 블록의 나머지 두 모서리에 동그란 나무
  const trunkGeo = new THREE.CylinderGeometry(0.02, 0.025, 0.14, 6).translate(0, 0.07, 0)
  const trunkMat = flat(0x9c8673)
  const crownGeo = new THREE.SphereGeometry(0.13, 14, 10)
  const crownMat = flat(0x8fcaa6, { roughness: 0.9 })
  for (let r = 0; r < 3; r++) {
    for (let c = 0; c < 3; c++) {
      const cx = (c - 1) * CELL
      const cz = (r - 1) * CELL
      ;[[1, -1], [-1, 1]].forEach(([sx, sz]) => {
        const tree = new THREE.Group()
        tree.position.set(cx + sx * (e - 0.05), 0.06, cz + sz * (e - 0.05))
        tree.add(new THREE.Mesh(trunkGeo, trunkMat))
        const crown = new THREE.Mesh(crownGeo, crownMat)
        crown.position.y = 0.24
        crown.scale.set(1, 1.1, 1)
        crown.castShadow = true
        tree.add(crown)
        group.add(tree)
      })
    }
  }

  // 자동차 몇 대 (차선 양쪽에 정지해 있는 작은 차)
  const carGeo = new THREE.BoxGeometry(0.26, 0.07, 0.13).translate(0, 0.055, 0)
  const cabinGeo = new THREE.BoxGeometry(0.14, 0.05, 0.11).translate(-0.01, 0.11, 0)
  const cabinMat = flat(0x9fb0d4, { roughness: 0.3 })
  const cars = [
    [-CELL * 1.05, -CELL / 2 + 0.17, 0, 0xffffff],
    [CELL * 0.12, -CELL / 2 - 0.17, Math.PI, 0x7ea4f0],
    [CELL / 2 - 0.17, CELL * 0.95, Math.PI / 2, 0xffffff],
    [-CELL / 2 + 0.17, -CELL * 0.1, -Math.PI / 2, 0xf2c46d],
    [CELL * 1.1, CELL / 2 + 0.17, 0, 0xe8ecf4],
  ]
  cars.forEach(([x, z, rot, color]) => {
    const car = new THREE.Group()
    car.position.set(x, 0, z)
    car.rotation.y = rot
    const bodyMesh = new THREE.Mesh(carGeo, flat(color, { roughness: 0.4 }))
    bodyMesh.castShadow = true
    car.add(bodyMesh)
    car.add(new THREE.Mesh(cabinGeo, cabinMat))
    group.add(car)
  })
}

// ---------- 건물 하나 ----------
function buildBuilding(comp, shared) {
  const h = heightOf(comp.level)
  const root = new THREE.Group()
  const [r, c] = comp.grid
  root.position.set((c - 1) * CELL, 0.06, (r - 1) * CELL)

  // 받침
  const plinthMat = new THREE.MeshStandardMaterial({ color: 0xe6ecf8, roughness: 0.8, transparent: true })
  const plinth = new THREE.Mesh(shared.plinthGeo, plinthMat)
  plinth.receiveShadow = true
  root.add(plinth)

  // 유리 몸체 (옆면 4개는 높이에 맞춘 커튼월 텍스처)
  const map = canvasTexture(glassCanvas(h))
  // 유리: 매끈하고(낮은 roughness) 주변이 은은하게 비친다(envMap은 setGlassEnvironment에서)
  const side = new THREE.MeshStandardMaterial({ map, color: COLORS.base, roughness: 0.1, metalness: 0.22, envMapIntensity: 0.55, transparent: true })
  const roofMat = new THREE.MeshStandardMaterial({ map: shared.roofTex, color: COLORS.base, roughness: 0.6, transparent: true })
  const body = new THREE.Mesh(shared.bodyGeo, [side, side, roofMat, side, side, side])
  body.scale.y = h
  body.position.y = PLINTH
  body.castShadow = true
  body.userData.id = comp.id
  root.add(body)

  // 유리 모서리 하이라이트 (흰 선)
  const edgeMat = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.8 })
  const edges = new THREE.LineSegments(shared.bodyEdges, edgeMat)
  edges.scale.y = h
  edges.position.y = PLINTH
  root.add(edges)

  // 옥상 난간
  const parapet = new THREE.Mesh(shared.roofGeo, roofMat)
  parapet.position.y = PLINTH + h
  parapet.castShadow = true
  root.add(parapet)

  // 옥상 설비(공조기·계단실) + 1층 캐노피: 막대가 아니라 사무실 건물처럼 보이게
  const unitMat = new THREE.MeshStandardMaterial({ color: 0xeef2fa, roughness: 0.7, transparent: true })
  const unitA = new THREE.Mesh(shared.unitGeoA, unitMat)
  unitA.position.set(-0.18, PLINTH + h + ROOF, -0.12)
  unitA.castShadow = true
  root.add(unitA)
  const unitB = new THREE.Mesh(shared.unitGeoB, unitMat)
  unitB.position.set(0.22, PLINTH + h + ROOF, 0.16)
  root.add(unitB)
  const canopy = new THREE.Mesh(shared.canopyGeo, unitMat)
  canopy.position.set(0, PLINTH + shared.canopyY, FOOT / 2 + 0.07)
  canopy.castShadow = true
  root.add(canopy)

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
    fadeMats: [side, roofMat, plinthMat, unitMat],
    mats: { side, roofMat, edgeMat, frameMat, fillMat, ringMat, glowMat },
    frame,
    labelY: PLINTH + h + ROOF + 0.12,
  }
}

// ---------- 장면 ----------
export function createCityScene(competencies) {
  const scene = new THREE.Scene()
  scene.add(new THREE.HemisphereLight(0xffffff, 0xdbe4f6, 1.7))
  // 그림자를 만드는 해: 오른쪽 아래로 그림자가 지도록
  const sun = new THREE.DirectionalLight(0xffffff, 1.6)
  sun.position.set(-6, 10, 5)
  // 해는 보는 방향을 따라 돈다: 돌려 봐도 그림자가 늘 화면 오른쪽 아래로 자연스럽게 진다
  const SUN_R = Math.hypot(-6, 5)
  const SUN_OFFSET = Math.atan2(-6, 5) - Math.PI / 4 // 처음 시점(theta = π/4) 기준 해의 상대 방위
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
    unitGeoA: new THREE.BoxGeometry(0.34, 0.12, 0.26).translate(0, 0.06, 0),
    unitGeoB: new THREE.BoxGeometry(0.2, 0.08, 0.2).translate(0, 0.04, 0),
    canopyGeo: new THREE.BoxGeometry(0.5, 0.025, 0.14),
    canopyY: 0.19 * 1.35 * 0.88, // 로비 유리 바로 위 (glassCanvas의 층 높이·로비 비율과 같게)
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
      b.mats.edgeMat.opacity = 0.8 * b.mats.side.opacity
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
      b.labelY = PLINTH + Math.max(b.height + ROOF + 0.12, b.frame.scale.y)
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
    envTarget?.dispose()
  }

  // 매 프레임: 카메라의 수평 방위에 맞춰 해 위치를 옮긴다 (그림자가 시점과 함께 움직임)
  function followCamera(camera) {
    const az = Math.atan2(camera.position.x, camera.position.z) + SUN_OFFSET
    sun.position.set(Math.sin(az) * SUN_R, 10, Math.cos(az) * SUN_R)
  }

  // 유리 반사용 환경맵 (방 조명 환경을 미리 구워 건물 외벽에만 쓴다: 바닥·도로 밝기는 그대로)
  let envTarget = null
  function setGlassEnvironment(renderer) {
    const pmrem = new THREE.PMREMGenerator(renderer)
    envTarget = pmrem.fromScene(new RoomEnvironment(), 0.04)
    pmrem.dispose()
    buildings.forEach((b) => {
      b.mats.side.envMap = envTarget.texture
      b.mats.side.needsUpdate = true
    })
  }

  return { scene, city, buildings, bodies, update, followCamera, setGlassEnvironment, dispose }
}
