// 진로로드맵을 A4 가로 PDF로 저장한다. 기본은 2쪽(진로로드맵 / 추천 비교과)이고, 색과 모양은 화면(career.css)과 같다
//   한 쪽을 넘치면 글자 크기는 두고 칸 높이부터 줄인다. 그래도 넘치면 이수 비교과를 다음 쪽으로 옮긴다
import { downloadBlob, jpegsToPdf } from '../../shared/pdf.js'
import { FONT, INK, loadImage, rr, text } from '../roadmap/pdfSheet.js'
import { toAreas, toProgramPlan } from './programs.js'
import currentBadge from './currentSemester.svg'

// 크기는 모두 px. 종이는 화면과 같은 1440 폭이고, 높이는 A4 가로(297:210)에 맞춘다
const W = 1440
const H = 1018
const SCALE = 2.2 // 인쇄해도 글자가 또렷한 배율(약 270dpi)
const A4 = { w: 841.89, h: 595.28 } // pt
const LEFT = 42
const BOX_W = W - LEFT * 2
const BOTTOM = 958 // 상자가 내려올 수 있는 끝. 그 아래는 바닥글
const PAGE_TOP = 96 // 2쪽부터 첫 제목의 위치
const MAP_TOP = 176 // 1쪽 진로로드맵 제목의 위치
const HEAD = 43 // 제목에서 상자까지
const BETWEEN = 60 // 섹션 사이

const NAVY = '#002e9e'
const PICK_LINE = '#5f82d8' // 추천 과목 외곽선 색
const PICK_WIDTH = 1 // 추천 과목 외곽선 두께 (화면은 career.css의 --pick-line)
const BLUE = '#0f5be8'
const LINE = '#e2e8f0'
const GRAY = '#667085'
const PALE = '#8a95aa'

// 과목·비교과 칸. ROW는 칸 41 + 간격 7이고, ROW_MIN까지 줄여도 이름 두 줄이 들어간다
const GAP = 7
const ROW = 48
const ROW_MIN = 40
const LABELS_H = 59 // 상자 위에서 첫 칸까지(학기 이름)
const BAND_H = 56 // 이수 비교과 띠의 위에서 첫 칸까지(제목)
const PAD_B = 28
const NOTE_H = 26 // '표시하지 않았어요' 안내
// 추천 비교과 칸. 이름 한 줄 + 유형·날짜 한 줄
const PICK = 68
const PICK_MIN = 50
const PICK_TOP = 58
const PICK_B = 16


// 쪽 나누기. 과목·비교과·추천의 가장 긴 줄 수로 칸 높이와 쪽을 정한다. 한 학기의 목록은 두 쪽으로 나뉘지 않는다
//   courses: 학기당 최대 과목 수, programs: 학기당 최대 비교과 수(띠를 넣지 않으면 0), note: 안내 줄이 있는가, picks: 분야당 최대 추천 수(없으면 0)
//   돌려주는 값: 쪽마다 [{ kind: 'map' | 'taken' | 'picks', top, row, band(과목 아래에 이수 비교과를 붙이는가) }]
export function planPages({ courses, programs, note, picks }) {
  const extra = note ? NOTE_H : 0
  const mapRoom = BOTTOM - MAP_TOP - HEAD
  const both = (mapRoom - LABELS_H - (24 - GAP) - BAND_H - (PAD_B - GAP) - extra) / (courses + programs)
  const pages = []
  if (!programs || both >= ROW_MIN) {
    const row = programs ? both : (mapRoom - LABELS_H - (PAD_B - GAP)) / courses
    pages.push([{ kind: 'map', top: MAP_TOP, row: Math.min(ROW, row), band: !!programs }])
    if (picks) pages.push([])
  } else {
    pages.push([{ kind: 'map', top: MAP_TOP, row: Math.min(ROW, (mapRoom - LABELS_H - (PAD_B - GAP)) / courses), band: false }])
    const fixed = HEAD + LABELS_H + (PAD_B - GAP) + extra
    const row = Math.min(ROW, (BOTTOM - PAGE_TOP - fixed) / programs)
    pages.push([{ kind: 'taken', top: PAGE_TOP, row }])
    // 추천은 이수 비교과 아래에 자리가 남을 때만 이어 놓는다
    const top = PAGE_TOP + fixed + row * programs + BETWEEN
    if (picks && pickRow(top, picks) >= PICK_MIN) pages[1].push({ kind: 'picks', top, row: Math.min(PICK, pickRow(top, picks)) })
    else if (picks) pages.push([])
  }
  if (!pages.at(-1).length) pages.at(-1).push({ kind: 'picks', top: PAGE_TOP, row: Math.min(PICK, pickRow(PAGE_TOP, picks)) })
  return pages
}
const pickRow = (top, picks) => (BOTTOM - top - HEAD - PICK_TOP - PICK_B) / picks

//   name: 학생 이름(비로그인이면 null), job, tracks: [{ name }], semesters: toCoursePlan의 값, current: 현재 학기
//   codes: 고른 추천 과목(null이면 전체), credits·points: ProgressSummary와 같은 값, extra: 비교과 자료 상태 { status, data }
export async function saveCareerPdf({ siteName, title, caption, name, job, tracks, semesters, current, codes, credits, points, extra }) {
  if (document.fonts?.load) await Promise.all([500, 600, 700].map((w) => document.fonts.load(`${w} 13px ${FONT}`, '가A1')))
  const [logo, badge] = await Promise.all([loadImage('/logo-full.png'), loadImage(currentBadge)])

  const loaded = extra?.status === 'ready'
  const plan = toProgramPlan(loaded ? extra.data : {})
  const areas = loaded ? toAreas(extra.data) : []
  const most = (lists) => Math.max(0, ...lists.map((l) => l.length))
  const message = !loaded ? '비교과를 불러오지 못했어요' : most(plan.semesters.map((s) => s.programs)) || plan.unplaced ? null : '아직 이수한 비교과가 없어요'
  const taken = { ...plan, message }
  const pages = planPages({
    courses: Math.max(1, most(semesters.map((s) => s.courses))),
    programs: name ? Math.max(1, most(plan.semesters.map((s) => s.programs))) : 0, // 비로그인이면 이수 기록이 없으므로 넣지 않는다
    note: name && plan.unplaced > 0,
    picks: most(areas.map((a) => a.programs)),
  })

  const isOff = (c) => c.state === 'todo' && !!codes && !codes.includes(c.code)
  const path = `${job}  ›  ${tracks.map((t) => t.name).join(' + ')}`
  const sheets = pages.map((parts, i) => {
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(W * SCALE)
    canvas.height = Math.round(H * SCALE)
    const ctx = canvas.getContext('2d')
    ctx.scale(SCALE, SCALE)
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, W, H)

    if (logo) ctx.drawImage(logo, LEFT, 34, 30 * (logo.width / logo.height), 30)
    if (i === 0) drawTop(ctx, { title: name ? `${name} 님의 ${title}` : title, path, credits, points })
    else text(ctx, name ? `${name}  ·  ${path}` : path, W - LEFT, 54, { size: 13, weight: 500, color: PALE, align: 'right', max: 1000 })
    text(ctx, caption, LEFT, H - 30, { size: 12, weight: 500, color: PALE })
    text(ctx, `${i + 1} / ${pages.length}`, W - LEFT, H - 30, { size: 12, weight: 500, color: PALE, align: 'right' })

    for (const p of parts) {
      if (p.kind === 'map') drawMap(ctx, { ...p, title, semesters, isOff, current, badge, taken: p.band ? taken : null })
      else if (p.kind === 'taken') drawTaken(ctx, { ...p, taken, current, badge })
      else drawPicks(ctx, { ...p, areas })
    }
    return canvas
  })
  downloadBlob(await toPdf(sheets), `${siteName}_${job}_${title}.pdf`)
}

async function toPdf(sheets) {
  const pages = await Promise.all(
    sheets.map(async (canvas) => {
      const jpeg = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.92))
      return { jpeg: new Uint8Array(await jpeg.arrayBuffer()), width: canvas.width, height: canvas.height, pageWidth: A4.w, pageHeight: A4.h, x: 0, y: 0, drawWidth: A4.w, drawHeight: A4.h }
    }),
  )
  return jpegsToPdf(pages)
}

// ---------- 1쪽 머리글: 제목, 직업·트랙, 취득 현황 ----------
function drawTop(ctx, { title, path, credits, points }) {
  text(ctx, new Date().toLocaleDateString('ko-KR', { year: 'numeric', month: 'long', day: 'numeric' }), W - LEFT, 54, { size: 13, weight: 500, color: PALE, align: 'right' })
  const meters = [
    { label: '취득 예정 학점', value: credits, note: credits && `이수 ${credits.done}학점` },
    points !== undefined && { label: '비교과 점수', value: points, note: points && `이수 ${points.count}개` },
  ].filter(Boolean)
  const w = 249
  const x0 = W - LEFT - meters.length * w - (meters.length - 1) * 20
  text(ctx, title, LEFT, 112, { size: 28, weight: 700, max: x0 - LEFT - 40 })
  text(ctx, path, LEFT, 142, { size: 16, weight: 700, color: NAVY, max: x0 - LEFT - 40 })
  meters.forEach((m, i) => drawMeter(ctx, x0 + i * (w + 20), w, m))
}

// 막대 전체가 기준이고, 기준을 넘으면 넘은 값까지를 전체로 보고 기준 자리에 흰 눈금을 남긴다
function drawMeter(ctx, x, w, { label, value, note }) {
  text(ctx, label, x, 92, { size: 13, weight: 600, color: GRAY })
  const n = text(ctx, value ? String(value.total) : '–', x, 120, { size: 24, weight: 700, color: NAVY })
  if (value) text(ctx, `/ ${value.goal}`, x + n + 6, 120, { size: 14, weight: 500, color: PALE })
  if (note) text(ctx, note, x + w, 118, { size: 12.5, weight: 500, color: GRAY, align: 'right' })
  ctx.save()
  rr(ctx, x, 134, w, 8, 4)
  ctx.clip()
  ctx.fillStyle = '#e8ecf3'
  ctx.fillRect(x, 134, w, 8)
  if (value) {
    const full = Math.max(value.total, value.goal)
    const fill = (v, color) => {
      if (!v) return
      rr(ctx, x, 134, Math.max(8, (w * v) / full), 8, 4)
      ctx.fillStyle = color
      ctx.fill()
    }
    fill(value.total, '#a9c3f5')
    fill(value.done, BLUE)
    if (value.total > value.goal) {
      ctx.fillStyle = '#fff'
      ctx.fillRect(x + (w * value.goal) / full, 134, 2, 8)
    }
  }
  ctx.restore()
}

// ---------- 진로로드맵 ----------
const COL = (BOX_W - 56 - 32 * 3) / 4 // 학년 하나의 폭
const CELL = (COL - 12) / 2
const colX = (i) => LEFT + 28 + Math.floor(i / 2) * (COL + 32) + (i % 2) * (CELL + 12)

function drawMap(ctx, { top, row, title, semesters, isOff, current, badge, taken }) {
  drawTitle(ctx, top, title)
  drawLegend(ctx, top, semesters.some((s) => s.courses.some(isOff)))
  const y = top + HEAD
  const n = Math.max(1, ...semesters.map((s) => s.courses.length))
  const end = y + LABELS_H + n * row - GAP // 가장 긴 학기의 마지막 과목 끝
  const rows = taken && Math.max(1, ...taken.semesters.map((s) => s.programs.length))
  const bandTop = end + 24
  const h = taken ? bandTop + BAND_H + rows * row - GAP + (taken.unplaced ? NOTE_H : 0) + PAD_B - y : end + PAD_B - y
  drawBox(ctx, y, h, taken && { top: bandTop })

  drawLabels(ctx, y, semesters, current, badge)
  drawDividers(ctx, y + LABELS_H, end)
  semesters.forEach((s, i) => s.courses.forEach((c, k) => drawCourse(ctx, colX(i), y + LABELS_H + k * row, row - GAP, c, isOff(c))))
  if (taken) {
    text(ctx, '이수 비교과', LEFT + 29, bandTop + 36, { size: 16, weight: 700 })
    drawPrograms(ctx, bandTop + BAND_H, row, rows, taken, current)
  }
}

// 이수 비교과만 따로 놓는 쪽. 학기 이름을 다시 적는다
function drawTaken(ctx, { top, row, taken, current, badge }) {
  drawTitle(ctx, top, '이수 비교과')
  const y = top + HEAD
  const rows = Math.max(1, ...taken.semesters.map((s) => s.programs.length))
  drawBox(ctx, y, LABELS_H + rows * row - GAP + (taken.unplaced ? NOTE_H : 0) + PAD_B)
  drawLabels(ctx, y, taken.semesters, current, badge)
  drawPrograms(ctx, y + LABELS_H, row, rows, taken, current)
}

function drawPrograms(ctx, y, row, rows, { semesters, unplaced, message }, current) {
  const h = row - GAP
  if (message) return void text(ctx, message, W / 2, y + h / 2 + 5, { size: 13, weight: 500, color: GRAY, align: 'center' })
  drawDividers(ctx, y, y + rows * row - GAP)
  semesters.forEach((s, i) => {
    s.programs.forEach((p, k) => {
      cell(ctx, colX(i), y + k * row, CELL, h, '#fff', '#dde1e7')
      drawName(ctx, p.name, colX(i) + 13, y + k * row, CELL - 26, h)
    })
    if (!s.programs.length && (!current || s.label <= current)) {
      cell(ctx, colX(i), y, CELL, h, '#f8fafc', '#cbd5e1', true)
      text(ctx, '이수 내역 없음', colX(i) + CELL / 2, y + h / 2 + 4.6, { size: 13, weight: 500, color: '#94a3b8', align: 'center' })
    }
  })
  if (unplaced) text(ctx, `학기를 알 수 없는 비교과 ${unplaced}개는 표시하지 않았어요`, LEFT + 28, y + rows * row - GAP + 28, { size: 12.5, weight: 500, color: GRAY })
}

function drawCourse(ctx, x, y, h, course, off) {
  const { state } = course
  const pick = !off && state !== 'extra' // 추천 과목은 파란 외곽선
  cell(ctx, x, y, CELL, h, '#fff', off ? '#c3cad6' : pick ? PICK_LINE : '#b4bdcb', off, 6, pick ? PICK_WIDTH : 1)
  if (state !== 'todo') drawIndex(ctx, x, y, CELL, h, 6, 13, NAVY)
  drawName(ctx, course.name, x + 13, y, CELL - 26, h, off ? '#7b869b' : INK)
}

// 이수 완료 인덱스: 둥근 모서리에 맞춰 자른 삼각형
function drawIndex(ctx, x, y, w, h, r, size, color) {
  ctx.save()
  rr(ctx, x, y, w, h, r)
  ctx.clip()
  ctx.beginPath()
  ctx.moveTo(x + w - size, y)
  ctx.lineTo(x + w, y)
  ctx.lineTo(x + w, y + size)
  ctx.closePath()
  ctx.fillStyle = color
  ctx.fill()
  ctx.restore()
}

function cell(ctx, x, y, w, h, fill, line, dashed = false, r = 6, width = 1) {
  rr(ctx, x + width / 2, y + width / 2, w - width, h - width, r - width / 2)
  ctx.fillStyle = fill
  ctx.fill()
  ctx.lineWidth = width
  ctx.strokeStyle = line
  ctx.setLineDash(dashed ? [3, 3] : [])
  ctx.stroke()
  ctx.setLineDash([])
}

// 칸 안의 이름. 두 줄까지 쓰고, 넘치면 글자를 조금 줄여 본 뒤 말줄임한다
function drawName(ctx, name, x, y, max, h, color = INK) {
  const most = h >= 32 ? 2 : 1 // 칸이 낮으면 한 줄만
  let size = 13
  let lines = wrap(ctx, name, max, size)
  while (lines.length > most && size > 11) lines = wrap(ctx, name, max, (size -= 0.5))
  if (lines.length > most) lines = [...lines.slice(0, most - 1), lines.slice(most - 1).join(' ')]
  const step = size * 1.26
  const first = y + h / 2 + size * 0.36 - ((lines.length - 1) * step) / 2
  lines.forEach((s, i) => text(ctx, s, x, first + i * step, { size, weight: 500, color, max }))
}

// 띄어쓰기에서 줄을 나누고, 한 낱말이 폭보다 길면 글자에서 나눈다. 두 줄이면 두 줄의 길이를 비슷하게 맞춘다
function wrap(ctx, s, max, size) {
  ctx.font = `500 ${size}px ${FONT}`
  const width = (v) => ctx.measureText(v).width
  if (width(s) <= max) return [s]
  const words = s.split(' ')
  const halves = words.slice(1).map((_, i) => [words.slice(0, i + 1).join(' '), words.slice(i + 1).join(' ')])
  const longer = (pair) => Math.max(...pair.map(width))
  const best = halves.filter((p) => longer(p) <= max).sort((a, b) => longer(a) - longer(b))[0]
  if (best) return best
  const lines = []
  let line = ''
  for (const word of words) {
    const joined = line ? `${line} ${word}` : word
    if (width(joined) <= max) line = joined
    else {
      if (line) lines.push(line)
      line = word
      while (width(line) > max) {
        let n = line.length - 1
        while (n > 1 && width(line.slice(0, n)) > max) n--
        lines.push(line.slice(0, n))
        line = line.slice(n)
      }
    }
  }
  return [...lines, line]
}

// ---------- 추천 비교과. 종이에서는 설명을 띄울 수 없으므로 유형·점수·날짜를 칸 안에 적는다 ----------
function drawPicks(ctx, { top, row, areas }) {
  drawTitle(ctx, top, '추천 비교과')
  text(ctx, '신청 마감이 지난 프로그램은 뺐어요', W - LEFT, top + 15, { size: 12.5, weight: 500, color: PALE, align: 'right' })
  const y = top + HEAD
  const n = Math.max(...areas.map((a) => a.programs.length))
  const listH = n * row - 8
  drawBox(ctx, y, PICK_TOP + n * row + PICK_B)
  const w = (BOX_W - 56 - 32 * (areas.length - 1)) / areas.length
  areas.forEach((a, i) => {
    const x = LEFT + 28 + i * (w + 32)
    if (i) vline(ctx, x - 16, y + PICK_TOP, y + PICK_TOP + listH)
    text(ctx, a.name, x + 1, y + 38, { size: 16, weight: 700, max: w - 60 })
    text(ctx, `${a.programs.length}개`, x + w - 1, y + 37.5, { size: 13, weight: 500, color: INK, align: 'right' })
    if (!a.programs.length) text(ctx, '지금 신청할 수 있는 비교과가 없어요', x + 1, y + PICK_TOP + 20, { size: 13, weight: 500, color: GRAY })
    a.programs.forEach((p, k) => {
      const [cy, h] = [y + PICK_TOP + k * row, row - 8]
      cell(ctx, x, cy, w, h, '#fff', '#dde1e7')
      const line = Math.min(20, h * 0.4) // 두 줄 사이
      const upper = cy + h / 2 + 4.8 - line / 2
      const point = text(ctx, `+${p.point}`, x + w - 14, upper, { size: 13.5, weight: 700, color: NAVY, align: 'right' })
      const room = w - 28 - point - 14
      let size = 13.5
      ctx.font = `600 ${size}px ${FONT}`
      while (ctx.measureText(p.name).width > room && size > 12) ctx.font = `600 ${(size -= 0.5)}px ${FONT}`
      text(ctx, p.name, x + 14, upper, { size, weight: 600, max: room })
      const facts = [p.type, p.apply && `신청 ${p.apply}`, p.run && `운영 ${p.run}`].filter(Boolean).join('  ·  ')
      text(ctx, facts, x + 14, upper + line, { size: 12, weight: 500, color: GRAY, max: w - 28 })
    })
  })
}

// ---------- 함께 쓰는 조각 ----------
function drawTitle(ctx, y, title) {
  ctx.fillStyle = NAVY
  ctx.fillRect(LEFT, y, 6, 19)
  text(ctx, title, LEFT + 13, y + 16.7, { size: 20, weight: 700 })
}

function drawLegend(ctx, top, hasOff) {
  const items = [['추천 과목', PICK_LINE, 'pick'], ['추천 외', '#b4bdcb'], ['이수 완료', '#b4bdcb', 'index'], hasOff && ['뺀 과목', '#aab3c2', 'dash']].filter(Boolean)
  let x = W - LEFT
  for (const [label, line, mark] of items.reverse()) {
    x -= text(ctx, label, x, top + 14.6, { size: 13, weight: 500, color: '#4a5368', align: 'right' }) + 22
    cell(ctx, x, top + 2, 15, 15, '#fff', line, mark === 'dash', 4, mark === 'pick' ? PICK_WIDTH : 1)
    if (mark === 'index') drawIndex(ctx, x, top + 2, 15, 15, 4, 10, NAVY)
    x -= 22
  }
}

// 상자. band가 있으면 그 아래의 바탕색을 바꾼다
function drawBox(ctx, y, h, band) {
  cell(ctx, LEFT, y, BOX_W, h, '#fff', LINE, false, 14.5)
  if (!band) return
  ctx.save()
  rr(ctx, LEFT + 1, y + 1, BOX_W - 2, h - 2, 13.5)
  ctx.clip()
  ctx.fillStyle = '#f6f8fb'
  ctx.fillRect(LEFT, band.top, BOX_W, y + h - band.top)
  ctx.fillStyle = LINE
  ctx.fillRect(LEFT, band.top, BOX_W, 1)
  ctx.restore()
}

function drawLabels(ctx, y, semesters, current, badge) {
  semesters.forEach((s, i) => {
    const w = text(ctx, s.label, colX(i) + 1, y + 38, { size: 16, weight: 700 })
    if (s.label === current && badge) ctx.drawImage(badge, colX(i) + 1 + w + 7, y + 24.5, 40, 16)
  })
}

const vline = (ctx, x, from, to) => {
  ctx.fillStyle = LINE
  ctx.fillRect(x - 0.5, from, 1, to - from)
}
const drawDividers = (ctx, from, to) => [2, 4, 6].forEach((i) => vline(ctx, colX(i) - 16, from, to))
