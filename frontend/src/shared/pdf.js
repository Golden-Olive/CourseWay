// JPEG 그림들을 PDF 파일로 묶는다. 외부 라이브러리 없이 PDF 파일 구조를 직접 만든다.

// pages: [{ jpeg(Uint8Array), width, height(그림 px), pageWidth, pageHeight(쪽 크기 pt), x, y, drawWidth, drawHeight(그림을 놓을 자리 pt, 원점은 왼쪽 아래) }]
export function jpegsToPdf(pages) {
  // 객체 번호: 1 카탈로그, 2 쪽 목록, 그 뒤로 쪽마다 3개(쪽, 그림, 그리기 명령)
  const kids = pages.map((_, i) => `${3 + i * 3} 0 R`).join(' ')
  const objs = ['<< /Type /Catalog /Pages 2 0 R >>', `<< /Type /Pages /Kids [${kids}] /Count ${pages.length} >>`]
  pages.forEach(({ jpeg, width, height, pageWidth, pageHeight, x, y, drawWidth, drawHeight }, i) => {
    const image = 4 + i * 3
    const draw = `q ${drawWidth} 0 0 ${drawHeight} ${x} ${y} cm /Im0 Do Q`
    objs.push(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pageWidth} ${pageHeight}] /Resources << /XObject << /Im0 ${image} 0 R >> >> /Contents ${image + 1} 0 R >>`,
      [`<< /Type /XObject /Subtype /Image /Width ${width} /Height ${height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`, jpeg, '\nendstream'],
      `<< /Length ${draw.length} >>\nstream\n${draw}\nendstream`,
    )
  })

  const enc = new TextEncoder()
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

export function downloadBlob(blob, fileName) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = fileName
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
