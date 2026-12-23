// 로드맵을 PDF 한 쪽으로 저장한다. 캔버스에 직접 그린 뒤, 그 그림(JPEG)을 PDF 페이지에 그대로 넣는다.
// 종이·머리글·카드 같은 공통 그리기는 pdfSheet.js에 있고, 비교과 PDF(extracurricular/exportExtracurricular.js)와 같이 쓴다.
import { BLUE, FONT, GRAY, INK, PAD, W, createSheet, drawCard, drawFoot, drawHead, loadImage, saveSheet, text } from './pdfSheet.js'

export async function saveRoadmapPdf({ siteName, title = '나의 상상로드', jobName, field, tracks, myLabel = '내 트랙', myLine = null, semesters, totalCredits, graduation, ncs, ncsGot, ncsNeed }) {
  if (document.fonts?.ready) await document.fonts.ready
  const logo = await loadImage('/logo-full.png')

  const GAP = 24
  const COLS = 4
  const cardW = (W - PAD * 2 - GAP * (COLS - 1)) / COLS
  const LINE = 38
  const rowCount = (r) => Math.max(...semesters.slice(r * COLS, r * COLS + COLS).map((s) => Math.max(s.courses.length, 1)))
  const cardH = (r) => 112 + rowCount(r) * LINE + 22
  const cardsTop = 262
  const rowTop = [cardsTop, cardsTop + cardH(0) + GAP]
  const cardsBottom = rowTop[1] + cardH(1)
  const sumTop = cardsBottom + 48
  // 요약 박스: 왼쪽(2/3) 직무역량·NCS(항목이 많아도 한 줄에 3개씩 늘어남), 오른쪽(1/3) 졸업학점 + 추천 트랙
  const NCS_COLS = 3
  const ncsRows = ncs ? Math.ceil(ncs.length / NCS_COLS) : 0
  const leftH = ncs ? 176 + (ncsRows - 1) * 44 + 56 : 164
  const rightH = 253 + (tracks.length - 1) * 44 + (myLine ? 44 : 0) + 56
  const sumH = Math.max(leftH, rightH)
  const H = sumTop + sumH + 120

  const { canvas, ctx } = createSheet(H)
  drawHead(ctx, { logo, title, jobName, field })

  // 학기 카드 8개
  semesters.forEach((s, i) => {
    const r = Math.floor(i / COLS)
    const c = i % COLS
    const x = PAD + c * (cardW + GAP)
    const y = rowTop[r]
    const h = cardH(r)
    drawCard(ctx, x, y, cardW, h, s.past ? '#eef1f6' : '#fff') // 이미 들은 학기는 연한 회색 카드
    text(ctx, s.label, x + 28, y + 62, { size: 46, weight: 800, color: s.past ? INK : BLUE })
    text(ctx, `${s.credits}학점`, x + cardW - 28, y + 58, { size: 22, color: '#8a95aa', align: 'right' })
    ctx.fillStyle = '#e8ecf4'
    ctx.fillRect(x + 28, y + 84, cardW - 56, 1)
    if (!s.courses.length) text(ctx, '선택한 과목 없음', x + 28, y + 128, { size: 22, color: '#b0b8c8' })
    s.courses.forEach((n, j) => {
      const yy = y + 128 + j * LINE
      ctx.beginPath()
      ctx.arc(x + 34, yy - 8, 5, 0, Math.PI * 2)
      ctx.fillStyle = BLUE
      ctx.fill()
      text(ctx, n.name, x + 54, yy, { size: 25, weight: 600, color: INK, max: cardW - 54 - (n.required ? 84 : 28) })
      if (n.required) {
        ctx.font = `600 25px ${FONT}`
        const nw = Math.min(ctx.measureText(n.name).width, cardW - 54 - 84)
        text(ctx, '필수', x + 54 + nw + 10, yy - 2, { size: 17, weight: 600, color: '#8a95aa' })
      }
    })
  })

  // 아래쪽: 결과 요약 (학기 카드와 같은 그림자/테두리)
  const BW = W - PAD * 2
  const SPAD = 56 // 박스 안쪽 여백(좌우 동일)
  drawCard(ctx, PAD, sumTop, BW, sumH)

  const leftW = BW * 0.72
  const colL = PAD + SPAD // 왼쪽 칸 시작
  const colR = PAD + leftW + SPAD // 오른쪽 칸 시작
  ctx.fillStyle = '#e8ecf4'
  ctx.fillRect(PAD + leftW, sumTop + 36, 1, sumH - 72) // 가운데 세로 구분선

  // 왼쪽: 직무역량 · NCS
  text(ctx, '직무역량 · NCS', colL, sumTop + 52, { size: 24, weight: 700, color: GRAY })
  if (ncs) {
    const nw = text(ctx, String(ncsGot), colL, sumTop + 120, { size: 64, weight: 800, color: BLUE })
    text(ctx, ` / ${ncsNeed}`, colL + nw, sumTop + 120, { size: 34, color: '#8a95aa' })
    const pitch = (leftW - SPAD * 2) / NCS_COLS // 항목 칸 간격
    ncs.forEach((u, i) => {
      const c = i % NCS_COLS // 한 줄에 3개씩 왼쪽에서 오른쪽으로
      const rIdx = Math.floor(i / NCS_COLS)
      const x0 = colL + c * pitch
      const yy = sumTop + 176 + rIdx * 44
      const full = u.got >= u.need
      const nameW = text(ctx, u.name, x0, yy, { size: 26, color: INK, max: pitch - 140 })
      text(ctx, `${u.got}/${u.need}`, x0 + nameW + 14, yy, { size: 26, weight: full ? 700 : 400, color: full ? BLUE : GRAY }) // 점수는 이름 바로 옆
    })
  } else {
    text(ctx, '준비 중', colL, sumTop + 112, { size: 30, color: '#8a95aa' })
  }

  // 오른쪽: 졸업학점 + 추천 트랙
  text(ctx, '졸업학점', colR, sumTop + 52, { size: 24, weight: 700, color: GRAY })
  const creditW = text(ctx, String(totalCredits), colR, sumTop + 120, { size: 64, weight: 800, color: BLUE })
  text(ctx, ` / ${graduation}`, colR + creditW, sumTop + 120, { size: 34, color: '#8a95aa' })
  ctx.fillStyle = '#e8ecf4'
  ctx.fillRect(colR, sumTop + 152, BW - leftW - SPAD * 2, 1) // 졸업학점 / 추천 트랙 사이 가로선
  text(ctx, '추천 트랙', colR, sumTop + 204, { size: 24, weight: 700, color: GRAY })
  tracks.forEach((tr, i) => {
    text(ctx, tr, colR, sumTop + 253 + i * 44, { size: 34, weight: 800, color: i === 0 ? BLUE : INK })
  })
  if (myLine) {
    const yy = sumTop + 253 + tracks.length * 44
    const lw = text(ctx, myLabel, colR, yy, { size: 20, weight: 600, color: '#8a95aa' })
    text(ctx, myLine, colR + lw + 14, yy, { size: 22, weight: 600, color: INK })
  }

  drawFoot(ctx, H)
  await saveSheet(canvas, `${siteName}_${jobName}_상상로드.pdf`)
}
