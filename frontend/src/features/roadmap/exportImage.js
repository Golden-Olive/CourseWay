// 로드맵을 PDF 한 쪽으로 저장한다. 캔버스에 직접 그린 뒤, 그 그림(JPEG)을 PDF 페이지에 그대로 넣는다.
// 외부 라이브러리 없이 PDF 파일 구조를 직접 만든다(글자는 그림이라 PDF 안에서 선택·검색되지 않는다).
const FONT = '"Pretendard Variable", Pretendard, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif'
const BLUE = '#0f5be8'
const INK = '#121a30'
const GRAY = '#5b6375'

function rr(ctx, x, y, w, h, r) {
  ctx.beginPath()
  ctx.moveTo(x + r, y)
  ctx.arcTo(x + w, y, x + w, y + h, r)
  ctx.arcTo(x + w, y + h, x, y + h, r)
  ctx.arcTo(x, y + h, x, y, r)
  ctx.arcTo(x, y, x + w, y, r)
  ctx.closePath()
}

function text(ctx, s, x, y, { size = 24, weight = 400, color = INK, align = 'left', max } = {}) {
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

function loadImage(src) {
  return new Promise((resolve) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => resolve(null)
    img.src = src
  })
}

export async function saveRoadmapPdf({ siteName, title = '나의 상상로드', jobName, field, tracks, myLabel = '내 트랙', myLine = null, semesters, totalCredits, graduation, ncs, ncsGot, ncsNeed }) {
  if (document.fonts?.ready) await document.fonts.ready
  const logo = await loadImage('/logo-full.png')

  const W = 1800
  const PAD = 80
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

  const scale = 1.5
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(W * scale)
  canvas.height = Math.round(H * scale)
  const ctx = canvas.getContext('2d')
  ctx.scale(scale, scale)

  ctx.fillStyle = '#f6f8fc'
  ctx.fillRect(0, 0, W, H)

  // 위쪽: 로고, 이름, 제목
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

  // 학기 카드 8개
  semesters.forEach((s, i) => {
    const r = Math.floor(i / COLS)
    const c = i % COLS
    const x = PAD + c * (cardW + GAP)
    const y = rowTop[r]
    const h = cardH(r)
    ctx.save()
    ctx.shadowColor = 'rgba(18, 26, 48, .07)'
    ctx.shadowBlur = 24
    ctx.shadowOffsetY = 6
    rr(ctx, x, y, cardW, h, 24)
    ctx.fillStyle = s.past ? '#eef1f6' : '#fff' // 이미 들은 학기는 연한 회색 카드
    ctx.fill()
    ctx.restore()
    rr(ctx, x + 0.5, y + 0.5, cardW - 1, h - 1, 24)
    ctx.strokeStyle = '#dbe2ef'
    ctx.lineWidth = 1
    ctx.stroke()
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
  ctx.save()
  ctx.shadowColor = 'rgba(18, 26, 48, .07)'
  ctx.shadowBlur = 24
  ctx.shadowOffsetY = 6
  rr(ctx, PAD, sumTop, BW, sumH, 24)
  ctx.fillStyle = '#fff'
  ctx.fill()
  ctx.restore()
  rr(ctx, PAD + 0.5, sumTop + 0.5, BW - 1, sumH - 1, 24)
  ctx.strokeStyle = '#dbe2ef'
  ctx.lineWidth = 1
  ctx.stroke()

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

  text(ctx, '한성대학교 HSU e-advisor 진로로드맵 공모전 · 팀 황금올리브', W / 2, H - 52, { size: 22, color: '#8a95aa', align: 'center' })

  const jpeg = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.92))
  const blob = jpegToPdf(new Uint8Array(await jpeg.arrayBuffer()), canvas.width, canvas.height)
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `${siteName}_${jobName}_상상로드.pdf`
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

// JPEG 한 장을 PDF 한 쪽으로 만든다. 쪽 크기는 그림 크기(px)를 pt로 바꾼 값(1px = 0.75pt).
function jpegToPdf(jpeg, w, h) {
  const pw = +(w * 0.75).toFixed(2)
  const ph = +(h * 0.75).toFixed(2)
  const enc = new TextEncoder()
  const draw = `q ${pw} 0 0 ${ph} 0 0 cm /Im0 Do Q`
  const objs = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pw} ${ph}] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>`,
    [`<< /Type /XObject /Subtype /Image /Width ${w} /Height ${h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`, jpeg, '\nendstream'],
    `<< /Length ${draw.length} >>\nstream\n${draw}\nendstream`,
  ]
  const parts = []
  let size = 0
  const push = (x) => {
    const b = typeof x === 'string' ? enc.encode(x) : x
    parts.push(b)
    size += b.length
  }
  push('%PDF-1.4\n')
  const offsets = []
  objs.forEach((o, i) => {
    offsets.push(size)
    push(`${i + 1} 0 obj\n`)
    ;(Array.isArray(o) ? o : [o]).forEach(push)
    push('\nendobj\n')
  })
  const xref = size
  push(`xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`)
  offsets.forEach((off) => push(`${String(off).padStart(10, '0')} 00000 n \n`))
  push(`trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`)
  return new Blob(parts, { type: 'application/pdf' })
}
