import { SITE, LINKS } from '../config/site.js'

export default function Footer({ onGuide, onSearch }) {
  return (
    <footer className="footer">
      <div className="foot-brand">
        <a className="foot-school" href="https://www.hansung.ac.kr" target="_blank" rel="noreferrer" aria-label="한성대학교 홈페이지">
          <img src="/logo.png" alt="" />
          한성대학교
        </a>
        <p>{SITE.caption}</p>
      </div>
      <nav className="foot-links" aria-label="바로가기">
        {LINKS.map((l) => (
          <a key={l.href} href={l.href} target="_blank" rel="noreferrer">
            {l.label}
          </a>
        ))}
        <a className="contact" href={`mailto:${SITE.contactEmail}`}>
          <b>Contact Us</b>
          {SITE.contactEmail}
        </a>
      </nav>
    </footer>
  )
}
