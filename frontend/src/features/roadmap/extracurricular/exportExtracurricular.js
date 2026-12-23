// '나의 비교과'를 PDF 한 쪽으로 저장한다. 상상로드 PDF(exportImage.js)와 같은 종이·머리글·카드를 쓴다.
import { BLUE, FONT, GRAY, INK, PAD, W, createSheet, drawCard, drawFoot, drawHead, loadImage, saveSheet, text } from '../pdfSheet.js'
import { typeInfo } from './programTypes.js'

const GAP = 24
const CARDS_TOP = 262
const TITLE = { size: 24, weight: 600 }
const TITLE_LINE = 32
const META_LINE = 28
const ROW_GAP = 20
const EMPTY_H = 48

// 이름을 폭에 맞춰 여러 줄로 나눈다(띄어쓰기 우선)
function wrap(ctx, s, max) {
  ctx.font = `${TITLE.weight} ${TITLE.size}px ${FONT}`
  const lines = []
  let rest = s.trim()
  while (ctx.measureText(rest).width > max && rest.length > 1) {
    let n = rest.length
    while (n > 1 && ctx.measureText(rest.slice(0, n)).width > max) n--
    const space = rest.lastIndexOf(' ', n)
    const cut = space > n / 2 ? space : n
    lines.push(rest.slice(0, cut).trimEnd())
    rest = rest.slice(cut).trimStart()
  }
  return [...lines, rest]
}

//   abilities: [{ name, programs: [{ title, point, type, applyText, runText }] }] (화면과 같은 목록)
//   record: 이수 현황 { total, goal, doneCount, donePrograms: [{ title, point, end }] }. 로그인하지 않았으면 null(요약 칸을 넣지 않는다)
export async function saveExtracurricularPdf({ siteName, title = '나의 비교과', jobName, field, abilities, record = null }) {
  if (document.fonts?.ready) await document.fonts.ready
  const logo = await loadImage('/logo-full.png')

  // 화면처럼 능력마다 카드 하나, 한 줄에 최대 4개
  const cols = Math.min(Math.max(abilities.length, 1), 4)
  const cardW = (W - PAD * 2 - GAP * (cols - 1)) / cols
  const nameW = cardW - 56 - 72 // 오른쪽 72px는 점수 자리
  const measure = document.createElement('canvas').getContext('2d')
  const cards = abilities.map((a) => {
    const rows = a.programs.map((p) => {
      const lines = wrap(measure, p.title, nameW)
      const meta = [typeInfo(p.type).tag, p.applyText && `신청 ${p.applyText}`, p.runText && `운영 ${p.runText}`].filter(Boolean).join(' · ')
      return { p, lines, meta, h: lines.length * TITLE_LINE + META_LINE + ROW_GAP }
    })
    return { name: a.name, rows, h: 104 + (rows.length ? rows.reduce((sum, r) => sum + r.h, 0) : EMPTY_H) + 12 }
  })
  const rowH = []
  cards.forEach((c, i) => {
    const r = Math.floor(i / cols)
    rowH[r] = Math.max(rowH[r] ?? 0, c.h)
  })
  const rowTop = rowH.map((_, r) => CARDS_TOP + rowH.slice(0, r).reduce((sum, h) => sum + h + GAP, 0))
  const cardsBottom = rowTop.at(-1) + rowH.at(-1)

  // 요약 박스: 왼쪽 이수한 비교과(한 줄에 2개씩), 오른쪽 취득 비교과 점수
  const DONE_COLS = 2
  const done = record?.donePrograms ?? []
  const sumTop = cardsBottom + 48
  const sumH = record ? Math.max(216, 116 + Math.ceil(done.length / DONE_COLS) * 44 + 12) : 0
  const H = (record ? sumTop + sumH : cardsBottom) + 120

  const { canvas, ctx } = createSheet(H)
  drawHead(ctx, { logo, title, jobName, field })

  cards.forEach((card, i) => {
    const r = Math.floor(i / cols)
    const x = PAD + (i % cols) * (cardW + GAP)
    const y = rowTop[r]
    drawCard(ctx, x, y, cardW, rowH[r])
    text(ctx, card.name, x + 28, y + 60, { size: 38, weight: 800, color: BLUE, max: cardW - 56 - 72 })
    text(ctx, `${card.rows.length}개`, x + cardW - 28, y + 58, { size: 22, color: '#8a95aa', align: 'right' })
    ctx.fillStyle = '#e8ecf4'
    ctx.fillRect(x + 28, y + 84, cardW - 56, 1)
    if (!card.rows.length) text(ctx, '참여할 수 있는 비교과 없음', x + 28, y + 128, { size: 22, color: '#b0b8c8' })
    let yy = y + 128
    card.rows.forEach(({ p, lines, meta, h }) => {
      lines.forEach((line, k) => text(ctx, line, x + 28, yy + k * TITLE_LINE, TITLE))
      text(ctx, `+${p.point}`, x + cardW - 28, yy, { size: 22, weight: 700, color: BLUE, align: 'right' })
      text(ctx, meta, x + 28, yy + lines.length * TITLE_LINE - 2, { size: 19, color: '#8a95aa', max: cardW - 56 })
      yy += h
    })
  })

  if (record) {
    const BW = W - PAD * 2
    const SPAD = 56 // 박스 안쪽 여백(좌우 동일)
    const leftW = BW * 0.72
    const colL = PAD + SPAD
    const colR = PAD + leftW + SPAD
    drawCard(ctx, PAD, sumTop, BW, sumH)
    ctx.fillStyle = '#e8ecf4'
    ctx.fillRect(PAD + leftW, sumTop + 36, 1, sumH - 72) // 가운데 세로 구분선

    text(ctx, '이수한 비교과', colL, sumTop + 52, { size: 24, weight: 700, color: GRAY })
    if (!done.length) text(ctx, '아직 이수한 비교과가 없어요', colL, sumTop + 112, { size: 26, color: '#8a95aa' })
    const pitch = (leftW - SPAD * 2) / DONE_COLS
    done.forEach((p, i) => {
      const x0 = colL + (i % DONE_COLS) * pitch
      const yy = sumTop + 112 + Math.floor(i / DONE_COLS) * 44
      const w = text(ctx, p.title, x0, yy, { size: 24, max: pitch - 110 })
      text(ctx, `+${p.point}`, x0 + w + 14, yy, { size: 24, weight: 700, color: BLUE })
    })

    text(ctx, '취득 비교과 점수', colR, sumTop + 52, { size: 24, weight: 700, color: GRAY })
    const totalW = text(ctx, String(record.total), colR, sumTop + 120, { size: 64, weight: 800, color: BLUE })
    text(ctx, ` / ${record.goal}`, colR + totalW, sumTop + 120, { size: 34, color: '#8a95aa' })
    text(ctx, `이수 ${record.doneCount}개 프로그램`, colR, sumTop + 168, { size: 24, weight: 600 })
  }

  drawFoot(ctx, H)
  await saveSheet(canvas, `${siteName}_${jobName}_비교과.pdf`)
}
