import { SITE, LINKS } from '../config/site.js'

// 진로로드맵 맨 아래의 푸터: 사이트 이름·소속과 학교 사이트 바로가기
export default function Footer() {
  return (
    <footer className="footer">
      <p>
        <b>{SITE.name}</b>
        {SITE.caption}
      </p>
      <nav className="foot-links" aria-label="학교 사이트 바로가기">
        {LINKS.map((l) => (
          <a key={l.href} href={l.href} target="_blank" rel="noreferrer">
            {l.label}
          </a>
        ))}
      </nav>
    </footer>
  )
}
