// 화면 밖에 그려 둔 쪽(.ja-report-page)들을 그림으로 찍어 PDF 파일로 바로 내려받는다
// 모든 쪽은 A4 가로. 쪽 상자의 비율은 jobAnalysis.css의 .ja-report-page에서 여백을 뺀 A4에 맞춰 둔다
// 브라우저 인쇄 창을 거치지 않는다. 그림 찍는 라이브러리는 저장할 때만 불러온다
import { downloadBlob, jpegsToPdf } from '../../../shared/pdf.js'

const mm = (v) => +((v * 72) / 25.4).toFixed(2) // mm → pt
const PAGE = { width: mm(297), height: mm(210), margin: mm(8) }
const IMAGE_WIDTH = 2200 // 한 쪽 그림의 가로 px

// 글꼴 CSS에서 문서에 실제로 쓰인 글자가 든 조각만 남긴다
// (Pretendard는 조각이 많아 전부 넣으면 쪽마다 4MB를 다시 읽느라 느려진다)
function keepUsedFonts(css, text) {
  const codes = [...new Set(text)].map((char) => char.codePointAt(0))
  return (css.match(/@font-face\s*{[^}]*}/g) ?? [])
    .filter((rule) => {
      const ranges = rule.match(/unicode-range:\s*([^;}]+)/i)?.[1].split(',')
      if (!ranges) return true
      return ranges.some((range) => {
        const [from, to = from] = range.trim().slice(2).split('-')
        const low = parseInt(from.replace(/\?/g, '0'), 16)
        const high = parseInt(to.replace(/\?/g, 'F'), 16)
        return codes.some((code) => code >= low && code <= high)
      })
    })
    .join('\n')
}

export async function savePagesAsPdf(root, fileName, isCancelled) {
  const { toJpeg, getFontEmbedCSS } = await import('html-to-image')
  await document.fonts.ready
  await Promise.all([...root.querySelectorAll('img')].map((img) => img.decode().catch(() => {})))

  const pages = [...root.querySelectorAll('.ja-report-page')]
  const fontEmbedCSS = keepUsedFonts(await getFontEmbedCSS(pages[0]), root.textContent) // 글꼴은 한 번만 읽어 모든 쪽에 쓴다
  const shots = []

  for (const page of pages) {
    if (isCancelled()) return
    const image = await toJpeg(page, { quality: 0.92, pixelRatio: IMAGE_WIDTH / page.offsetWidth, backgroundColor: '#fff', fontEmbedCSS })
    const drawWidth = +(PAGE.width - PAGE.margin * 2).toFixed(2)
    const drawHeight = +((drawWidth * page.offsetHeight) / page.offsetWidth).toFixed(2)
    const blob = await (await fetch(image)).blob()
    const { width, height } = await createImageBitmap(blob) // PDF에는 실제 그림 크기를 적어야 한다
    shots.push({
      jpeg: new Uint8Array(await blob.arrayBuffer()),
      width,
      height,
      pageWidth: PAGE.width,
      pageHeight: PAGE.height,
      x: PAGE.margin,
      y: PAGE.margin,
      drawWidth,
      drawHeight,
    })
  }
  if (!isCancelled()) downloadBlob(jpegsToPdf(shots), fileName)
}
