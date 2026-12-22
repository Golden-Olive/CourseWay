import { useEffect, useRef } from 'react'
import { draw, HEIGHT, WIDTH } from './loadingScene.js'

const START = 1.3 // 시작 장면(초). 신호가 모이는 중간부터 보여 줘 곧바로 첫 박자가 온다

// 결과를 기다리는 동안의 화면. note: 오래 걸릴 때의 설명(선택)
//   화면이 사라지면 그리기도 멈춘다. 모션 줄이기 설정에서는 한 장면만 그린다
export default function Loading({ text, note }) {
  const canvasRef = useRef(null)
  useEffect(() => {
    const canvas = canvasRef.current
    const scale = (canvas.clientWidth / WIDTH) * window.devicePixelRatio
    canvas.width = WIDTH * scale
    canvas.height = HEIGHT * scale
    const ctx = canvas.getContext('2d')
    ctx.scale(scale, scale)
    draw(ctx, START)
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const from = performance.now()
    let raf = requestAnimationFrame(function tick(now) {
      draw(ctx, START + Math.max(0, now - from) / 1000)
      raf = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(raf)
  }, [])

  return (
    <div className="flow-loading" role="status">
      <canvas ref={canvasRef} aria-hidden="true" />
      <p>{text}</p>
      {note && <small>{note}</small>}
    </div>
  )
}
