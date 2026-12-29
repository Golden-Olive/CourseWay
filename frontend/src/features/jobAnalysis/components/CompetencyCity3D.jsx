import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { configureRenderer, createCityScene } from './city/cityScene.js'
import { createCityControls, RADIUS } from './city/cityControls.js'

const VIEW_HEIGHT = 10.3 // 화면 세로에 들어가는 월드 단위 (직교 카메라)
const CITY_WIDTH = 13.4 // 도시 판의 가로 폭 + 양옆 여백 (월드 단위)
const TARGET = new THREE.Vector3(0, 1.1, 0)

// 역량 도시 3D: 장면은 competencies가 바뀔 때만 다시 만들고, 상태/선택은 ref로 넘겨 매 프레임 반영한다
export default function CompetencyCity3D({ competencies, states, selectedId, onSelect }) {
  const mountRef = useRef(null)
  const labelLayerRef = useRef(null)
  const controlsRef = useRef(null)
  const live = useRef({ states, selectedId, onSelect })
  live.current = { states, selectedId, onSelect }

  useEffect(() => {
    const mount = mountRef.current
    const layer = labelLayerRef.current
    const W = () => mount.clientWidth || 1
    const H = () => mount.clientHeight || 1

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1))
    renderer.setSize(W(), H())
    renderer.setClearColor(0, 0)
    configureRenderer(renderer)
    renderer.domElement.className = 'ja-city-canvas'
    mount.prepend(renderer.domElement)

    const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200)
    const fitCamera = () => {
      const aspect = W() / H()
      // 도시가 잘리지 않는 가장 가까운 거리. 자리가 좁거나 위에서 내려다볼수록 그만큼 물러난다
      const down = THREE.MathUtils.clamp((camera.position.y - TARGET.y) / RADIUS, 0, 1)
      const depth = CITY_WIDTH * down + 3.7 * Math.sqrt(1 - down * down)
      const viewHeight = Math.max(VIEW_HEIGHT, CITY_WIDTH / aspect, depth)
      camera.left = (-viewHeight * aspect) / 2
      camera.right = (viewHeight * aspect) / 2
      camera.top = viewHeight / 2
      camera.bottom = -viewHeight / 2
      camera.updateProjectionMatrix()
    }
    fitCamera()

    const city = createCityScene(competencies)
    city.setGlassEnvironment(renderer)
    const raycaster = new THREE.Raycaster()
    const hitId = (ndc) => {
      raycaster.setFromCamera(ndc, camera)
      return raycaster.intersectObjects(city.bodies)[0]?.object.userData.id ?? null
    }
    const controls = createCityControls({
      element: mount,
      camera,
      target: TARGET,
      onPick: (ndc) => live.current.onSelect?.(hitId(ndc)),
      onHover: (ndc) => mount.classList.toggle('is-hover', hitId(ndc) !== null),
    })
    controlsRef.current = controls

    // 건물마다 이름표 (3D 위치를 화면 좌표로 투영)
    const labels = city.buildings.map((b) => {
      const el = document.createElement('div')
      el.className = 'ja-city-label'
      const text = document.createElement('span')
      text.className = 'ja-mark'
      text.textContent = b.name
      el.appendChild(text)
      layer.appendChild(el)
      return { el, b, cls: '' }
    })

    const ro = new ResizeObserver(() => {
      renderer.setSize(W(), H())
      fitCamera()
      renderer.render(city.scene, camera) // 크기를 바꾸면 캔버스가 비워지므로 바로 다시 그려 깜빡임을 막는다
    })
    ro.observe(mount)

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const v = new THREE.Vector3()
    let frameId
    const loop = () => {
      const { states: st, selectedId: sel } = live.current
      const k = reduceMotion ? 1 : 0.12
      controls.update(reduceMotion ? 1 : 0.15)
      fitCamera()
      city.update(st, sel, k)
      city.followCamera(camera)
      renderer.render(city.scene, camera)
      labels.forEach((l) => {
        v.set(l.b.root.position.x, l.b.labelY + 0.45, l.b.root.position.z).project(camera)
        l.el.style.transform = `translate(${((v.x + 1) / 2) * W()}px, ${((1 - v.y) / 2) * H()}px) translate(-50%, -100%)`
        // 가까운 건물의 이름표가 위로 오게 (겹쳐도 앞쪽 글자는 온전히 보인다)
        l.el.style.zIndex = String(Math.round((1 - v.z) * 1000))
        const state = st?.[l.b.id]?.state ?? 'base'
        const cls = `ja-city-label is-${state}${l.b.id === sel ? ' is-selected' : ''}`
        if (cls !== l.cls) {
          l.el.className = cls
          l.cls = cls
        }
      })
      frameId = requestAnimationFrame(loop)
    }
    loop()

    return () => {
      cancelAnimationFrame(frameId)
      ro.disconnect()
      controls.dispose()
      controlsRef.current = null
      labels.forEach((l) => l.el.remove())
      city.dispose()
      renderer.dispose()
      renderer.domElement.remove()
    }
  }, [competencies])

  return (
    <div className="ja-city" ref={mountRef} role="img" aria-label="나의 직무 역량 3D 도시. 드래그해서 돌려 볼 수 있어요.">
      <div className="ja-city-labels" ref={labelLayerRef} aria-hidden="true" />
      <div className="ja-city-help">
        <span>드래그로 돌리기 · 휠로 확대</span>
        <button type="button" onClick={() => controlsRef.current?.reset()}>
          시점 초기화
        </button>
      </div>
    </div>
  )
}
