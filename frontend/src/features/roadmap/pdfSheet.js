// 상상로드·비교과 PDF가 같이 쓰는 그리기 도구: 종이(캔버스), 머리글, 카드, 바닥글, 저장.
// PDF 파일은 shared/pdf.js가 외부 라이브러리 없이 만든다(글자는 그림이라 PDF 안에서 선택·검색되지 않는다).
import { downloadBlob, jpegsToPdf } from '../../shared/pdf.js'

export const W = 1800 // 종이 폭
export const PAD = 80 // 종이 좌우 여백
export const FONT = '"Pretendard Variable", Pretendard, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif'
export const BLUE = '#0f5be8'
export const INK = '#121a30'
export const GRAY = '#5b6375'

export function rr(ctx, x, y, w, h, r) {
  ctx.beginPath()
  ctx.moveTo(x + r, y)
  ctx.arcTo(x + w, y, x + w, y + h, r)
  ctx.arcTo(x + w, y + h, x, y + h, r)
  ctx.arcTo(x, y + h, x, y, r)
  ctx.arcTo(x, y, x + w, y, r)
  ctx.closePath()
}

export function text(ctx, s, x, y, { size = 24, weight = 400, color = INK, align = 'left', max } = {}) {
  ctx.font = `${weight} ${size}px ${FONT}`
  ctx.fillStyle = color
  ctx.textAlign = align
  ctx.textBaseline = 'alphabetic'
  let out = s
  if (max) while (ctx.measureText(out).width > max && out.length > 1) out = out.slice(0, -1)
  if (out !== s) out = out.slice(0, -1) + '…'
  ctx.fillText(out, x, y)
  return ctx.measureText(out).width
}

export function loadImage(src) {
  return new Promise((resolve) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => resolve(null)
    img.src = src
  })
}

// 배경까지 칠한 종이. 내용이 아주 길면 캔버스 최대 높이(16384px)를 넘지 않게 배율을 줄인다
export function createSheet(H) {
  const scale = Math.min(1.5, 16000 / H)
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(W * scale)
  canvas.height = Math.round(H * scale)
  const ctx = canvas.getContext('2d')
  ctx.scale(scale, scale)

  ctx.fillStyle = '#f6f8fc'
  ctx.fillRect(0, 0, W, H)
  return { canvas, ctx }
}

// 위쪽: 로고, 날짜, 제목, 직업 이름표
export function drawHead(ctx, { logo, title, jobName, field }) {
  if (logo) ctx.drawImage(logo, PAD, 30, 84 * (logo.width / logo.height), 84) // 로고(한성길부기 워드마크)
  text(ctx, new Date().toLocaleDateString('ko-KR', { year: 'numeric', month: 'long', day: 'numeric' }), W - PAD, 94, { size: 24, color: '#8a95aa', align: 'right' })
  text(ctx, title, PAD, 190, { size: 64, weight: 800 })
  const tw = (() => {
    ctx.font = `800 64px ${FONT}`
    return ctx.measureText(title).width
  })()
  // 직업 이름표
  const chipX = PAD + tw + 36
  ctx.font = `800 34px ${FONT}`
  const cw = ctx.measureText(jobName).width + 56
  rr(ctx, chipX, 144, cw, 62, 31)
  ctx.fillStyle = field.color
  ctx.fill()
  text(ctx, jobName, chipX + 28, 188, { size: 34, weight: 800, color: field.ink })
}

// 그림자와 테두리가 있는 흰 카드
export function drawCard(ctx, x, y, w, h, fill = '#fff') {
  ctx.save()
  ctx.shadowColor = 'rgba(18, 26, 48, .07)'
  ctx.shadowBlur = 24
  ctx.shadowOffsetY = 6
  rr(ctx, x, y, w, h, 24)
  ctx.fillStyle = fill
  ctx.fill()
  ctx.restore()
  rr(ctx, x + 0.5, y + 0.5, w - 1, h - 1, 24)
  ctx.strokeStyle = '#dbe2ef'
  ctx.lineWidth = 1
  ctx.stroke()
}

export function drawFoot(ctx, H) {
  text(ctx, '한성대학교 HSU e-advisor 진로로드맵 공모전 · 팀 황금올리브', W / 2, H - 52, { size: 22, color: '#8a95aa', align: 'center' })
}

// 그린 종이를 PDF 한 쪽으로 만들어 내려받는다
export async function saveSheet(canvas, fileName) {
  const jpeg = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.92))
  // 쪽 크기는 그림 크기(px)를 pt로 바꾼 값(1px = 0.75pt)이고, 그림이 쪽을 가득 채운다
  const pw = +(canvas.width * 0.75).toFixed(2)
  const ph = +(canvas.height * 0.75).toFixed(2)
  const blob = jpegsToPdf([{ jpeg: new Uint8Array(await jpeg.arrayBuffer()), width: canvas.width, height: canvas.height, pageWidth: pw, pageHeight: ph, x: 0, y: 0, drawWidth: pw, drawHeight: ph }])
  downloadBlob(blob, fileName)
}
