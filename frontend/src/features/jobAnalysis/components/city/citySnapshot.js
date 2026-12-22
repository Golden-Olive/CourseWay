// 3D 도시를 화면에 띄우지 않고 그림으로 찍는다 (PDF 저장용). 처음 보는 각도 그대로 찍는다
import * as THREE from 'three'
import { configureRenderer, createCityScene } from './cityScene.js'
import { DEFAULT, RADIUS } from './cityControls.js'

// shots: [{ states, width, height, viewHeight }] → [{ src, width, height, labels }]
// labels는 그림 위에 HTML 이름표를 얹기 위한 위치(%)다
export function snapshotCity(competencies, target, shots) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true })
  renderer.setPixelRatio(2)
  renderer.setClearColor(0, 0)
  configureRenderer(renderer)

  const results = shots.map(({ states, width, height, viewHeight }) => {
    const city = createCityScene(competencies)
    city.setGlassEnvironment(renderer)
    renderer.setSize(width, height, false)

    const aspect = width / height
    const camera = new THREE.OrthographicCamera((-viewHeight * aspect) / 2, (viewHeight * aspect) / 2, viewHeight / 2, -viewHeight / 2, 0.1, 200)
    camera.position.setFromSpherical(new THREE.Spherical(RADIUS, DEFAULT.phi, DEFAULT.theta)).add(target)
    camera.lookAt(target)
    camera.updateMatrixWorld()

    city.update(states, null, 1)
    city.followCamera(camera)
    renderer.render(city.scene, camera)

    const v = new THREE.Vector3()
    const labels = city.buildings.map((b) => {
      v.set(b.root.position.x, b.labelY + 0.45, b.root.position.z).project(camera)
      return {
        id: b.id,
        name: b.name,
        state: states?.[b.id]?.state ?? 'base',
        x: ((v.x + 1) / 2) * 100,
        y: ((1 - v.y) / 2) * 100,
        z: Math.round((1 - v.z) * 1000),
      }
    })
    const src = renderer.domElement.toDataURL('image/png')
    city.dispose()
    return { src, width, height, labels }
  })

  renderer.dispose()
  renderer.forceContextLoss()
  return results
}
