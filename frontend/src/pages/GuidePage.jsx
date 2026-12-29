import { useEffect, useRef, useState } from 'react'
import { SITE } from '../shared/config/site.js'

// 사용법: 한 화면씩 넘어가는 구성. 그림은 실제 화면 캡처(가상 학생 계정)이고, 파일은 public/guide/에 있다
//   그림 파일이 아직 없으면 '그림 준비 중' 칸이 보인다. 파일을 넣으면 코드를 안 고쳐도 바뀐다
//   먼저 알아두기 그림: ratio=그림 가로/세로, terms의 y·x=그림 크기 대비 점 위치(0~1), q=제목, d=설명
//   화면이 바뀌면 그림을 다시 찍고 ratio와 점 위치를 맞춘다

const AW = 60 // 먼저 알아두기 그림 가로(rem)
const AGAP = 8 // 그림과 설명 사이(rem)
const CAPTURE = 1900 / 1021 // 캡처(주소창을 자른 1900×1021)의 비율

const ROAD_TERMS = {
  title: '먼저 알아두기',
  sub: SITE.career,
  img: '/guide/g-road.png',
  alt: '진로로드맵 화면',
  ratio: CAPTURE,
  terms: [
    { y: 0.134, x: 0.605, straight: true, q: '위쪽 선택창', d: '직업이나 트랙을 단계마다 골라요. 고른 것을 다시 누르면 취소돼요.\n끝까지 고르면 한 줄로 접혀요.\n고른 경로와 취득학점, 비교과 점수, PDF로 저장 버튼이 보여요.'  },
    { y: 0.21, x: 0.87, at: 18.6, q: '색 설명', d: '외곽선 색은 추천 여부, 칸 모서리의 남색 삼각형은 이수 여부예요.'  },
    { y: 0.888, x: 0.095, straight: true, q: '학기별 과목', d: '8개 학기가 한 상자에 모두 보여요. 과목에 마우스를 올리면 설명이 떠요.'  },
  ],
  next: '비교과도 알아부기',
}

const EC_TERMS = {
  title: '먼저 알아두기',
  sub: '비교과',
  img: '/guide/g-ec.png',
  alt: '이수 비교과와 추천 비교과 화면',
  ratio: CAPTURE,
  terms: [
    { y: 0.24, x: 0.2, near: true, straight: true, q: '이수 비교과', d: '로드맵 아래에 학기별로 이수한 비교과가 놓여요.\n유형 버튼으로 같은 유형만 골라 볼 수 있어요.' },
    { y: 0.55, x: 0.2, near: true, straight: true, q: '추천 비교과', d: '직업공통능력마다 한 칸씩, 도움이 되는 프로그램이 모여 있어요.\n능력 옆 숫자는 지금 신청할 수 있는 프로그램 수예요.\n프로그램에 마우스를 올리면 일정과 설명이 떠요.\n누르면 신청 페이지가 새 탭으로 열려요.' },
  ],
  next: '역량분석도 알아부기',
}

const JOB_TERMS = {
  title: '먼저 알아두기',
  sub: '역량분석',
  img: '/guide/g-ja.png',
  alt: '역량분석 기업 비교 화면',
  ratio: CAPTURE,
  terms: [
    { y: 0.289, x: 0.949, q: '종합 충족률', d: '기업이 요구하는 역량에 내가 얼마나 부합하는지 확인할 수 있어요.'  },
    { y: 0.573, x: 0.8, q: '기업별 요구 역량', d: '나의 수준과 기업이 원하는 수준을 겹쳐 보여 줘요.\n충족한 역량은 남색, 부족한 역량은 빨강이에요.\n충족률 아래 한 문장으로, 가장 부족한 역량과\n먼저 도전하면 좋은 방법을 알려줘요.'  },
    { y: 0.917, x: 0.684, at: 26, q: '요구 자격증', d: "기업이 요구하는 자격증이에요. 이미 갖고 있는 자격증에는 '보유'라고 표시돼요."  },
  ],
  next: '이제 사용법을 알아부기',
}

const FAQ = [
  { q: '로그인 없이도 쓸 수 있나요?', a: '아니요, 서비스는 로그인해야 쓸 수 있어요. 로그인하면 내 수강 기록과 트랙이 반영되고, 고른 과목도 서버에 저장돼요.' },
  { q: '직업이나 트랙을 바꾸려면 어떻게 하나요?', a: `위쪽 메뉴의 ${SITE.career}에서 '만들기'를 누르고 다시 고르면 돼요. 만든 로드맵은 '보기'에 모여 있어요.` },
  { q: '추천 과목은 꼭 그대로 들어야 하나요?', a: '아니요, 추천은 참고용이에요. 아직 듣지 않은 추천 과목은 눌러서 계획에서 뺄 수 있고, 다시 누르면 담겨요. 뺀 과목은 취득 예정 학점에서도 빠지고, 고른 상태는 저장돼요.' },
  { q: '검색에는 무엇을 물어볼 수 있나요?', a: '과목, 트랙, 직업, 졸업학점, 비교과까지 물어보면 돼요.' },
]

// 사용법 단계: t=제목, d=설명, img=그림 파일(없으면 빈 칸), cta=끝의 바로가기 버튼
const STEPS = [
  {
    t: `${SITE.career} 만들기`,
    d: "위쪽 메뉴의 진로로드맵에서 '만들기'를 누르면 선택창이 열려요. 직업을 고르면 어울리는 트랙 조합을,\n트랙이나 학과를 고르면 어울리는 직업을 추천해 줘요. 추천을 고르면 로드맵이 만들어져요.",
    frames: [
      { src: '/guide/f-make-1.webp', c: '기준을 골라요' },
      { src: '/guide/f-make-2.webp', c: '분야를 골라요' },
      { src: '/guide/f-make-3.webp', c: '추천 트랙 조합이 나와요' },
      { src: '/guide/f-make-4.webp', c: '마음에 드는 조합을 골라요' },
      { src: '/guide/f-make-5.webp', c: '로드맵이 만들어져요' },
    ],
    cta: 'roadmap',
  },
  {
    t: '추천 과목으로 계획 짜기',
    d: '과목에 마우스를 올리면 설명과 이수구분을 볼 수 있어요. 아직 듣지 않은 추천 과목을 누르면\n계획에서 빼거나 다시 담을 수 있고, 취득학점도 바로 계산돼요.',
    frames: [
      { src: '/guide/f-plan-1.webp', c: '추천 과목이 한눈에 보여요' },
      { src: '/guide/f-plan-2.webp', c: '과목에 마우스를 올리면 설명이 떠요' },
      { src: '/guide/f-plan-3.webp', c: '이수구분도 바로 확인해요' },
    ],
    link: '추천 과목으로 계획 짜부기',
  },
  {
    t: '비교과 찾고 신청하기',
    d: '로드맵 아래 추천 비교과에서 직업공통능력별로 도움이 되는 프로그램을 찾아요.\n마우스를 올리면 일정과 설명이 나오고, 누르면 신청 페이지가 새 탭으로 열려요.',
    frames: [
      { src: '/guide/f-apply-1.webp', c: '로드맵 아래에 비교과가 나와요' },
      { src: '/guide/f-apply-2.webp', c: '유형 보기로 골라 봐요' },
      { src: '/guide/f-apply-3.webp', c: '유형을 누르면 그 프로그램만 보여요' },
    ],
    link: '비교과 찾고 신청해부기',
  },
  {
    t: '검색으로 물어보기',
    d: '과목, 트랙, 직업, 졸업학점 등 궁금한 게 있으면 물어보세요. 추천 과목·비교과·직업 카드로 답해 줘요.\n답변을 받은 뒤에도 이어서 더 물어볼 수 있어요.',
    frames: [
      { src: '/guide/f-search-1.webp', c: '검색창에 궁금한 걸 적어요' },
      { src: '/guide/f-search-2.webp', c: '직업을 물으면 로드맵으로 답해 줘요' },
      { src: '/guide/f-search-4.webp', c: '로드맵 말고 다른 것도 물어볼 수 있어요' },
    ],
    link: '검색으로 물어부기',
    cta: 'search',
  },
  {
    t: '기업과 내 역량 비교하기',
    d: "역량분석에서 3D 도시로 내 보유 역량을 보고, '맞춤 기업 찾기'를 누르면 추천 기업을 확인할 수 있어요.\n기업을 고르면 충족률, 부족한 역량, 필요한 자격증을 알려 줘요.",
    frames: [
      { src: '/guide/f-compare-1.webp', c: '3D 도시로 내 역량을 봐요' },
      { src: '/guide/f-compare-2.webp', c: '맞춤 기업 목록이 나와요' },
      { src: '/guide/f-compare-4.webp', c: '기업을 고르면 맞춤 기업 목록이 나와요' },
    ],
    link: '기업과 내 역량 비교해부기',
    cta: 'job',
  },
  {
    t: 'PDF로 저장하기',
    d: '진로로드맵과 역량분석 모두 PDF로 저장할 수 있어요.\n자기소개서나 면접, 학업 계획을 세울 때 꺼내 써요.',
    img: '/guide/g-pdf-road.webp',
    img2: '/guide/g-pdf-acc.webp',

    link: 'PDF로 저장해부기',
  },
]

// 단계 끝 바로가기 버튼: cta 값 → 문구와 누르면 갈 곳(GuidePage의 prop 이름)
const CTA = {
  roadmap: { label: `${SITE.career} 만들러 가기`, go: 'onCareer' },
  search: { label: '검색하러 가기', go: 'onSearch' },
  job: { label: '역량분석 결과 보러 가기', go: 'onJobAnalysis' },
}

const LOGIN_FRAMES = [
  { src: '/guide/f-login-1.webp', c: '학번과 비밀번호를 입력해요' },
  { src: '/guide/f-login-2.webp', c: '학번과 비밀번호를 입력해요' },
  { src: '/guide/f-login-3.webp', c: '로그인하면 메인 화면이 나와요' },
]

const DIFF = '이 서비스는 로그인해야 쓸 수 있어요. 로그인하면 내 수강 기록·트랙·비교과가 반영되고, 고른 과목은 서버에 저장돼요. 역량분석도 내 역량으로 보여 줘요.'

const Arrow = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M4 12h15M13 6l6 6-6 6" />
  </svg>
)

// 그림. 파일이 없으면 '그림 준비 중' 칸
function Pic({ src, alt, ratio, className = '' }) {
  const [bad, setBad] = useState(false)
  if (bad) {
    return (
      <div className={`g-blank ${className}`} style={{ '--r': ratio }}>
        그림 준비 중
      </div>
    )
  }
  return <img className={className} src={src} alt={alt} loading="lazy" onError={() => setBad(true)} />
}

// 단계 그림: 사진 몇 장이 차례로 넘어가요. 화면에 보일 때만 움직이고, 마우스를 올리거나 점을 누르면 멈춰요.
function Reel({ frames, alt }) {
  const [i, setI] = useState(0)
  const [hold, setHold] = useState(false)
  const [seen, setSeen] = useState(false)
  const box = useRef(null)
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => {
      setSeen(e.isIntersecting)
      if (!e.isIntersecting) setI(0)
    }, { threshold: 0.5 })
    io.observe(box.current)
    return () => io.disconnect()
  }, [])
  useEffect(() => {
    if (!seen || hold || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const t = setTimeout(() => setI((k) => (k + 1) % frames.length), 650)
    return () => clearTimeout(t)
  }, [seen, hold, i, frames.length])
  return (
    <div className="g-reel-wrap" ref={box} onMouseEnter={() => setHold(true)} onMouseLeave={() => setHold(false)}>
      <div className="g-reel" style={{ '--r': CAPTURE }}>
        {frames.map((f, k) => (
          <img key={f.src} className={k === i ? 'on' : ''} src={f.src} alt={k === i ? `${alt} ${k + 1}단계: ${f.c}` : ''} />
        ))}
      </div>
      <p className="g-reel-cap">{frames[i].c}</p>
      <div className="g-reel-dots">
        {frames.map((f, k) => (
          <button key={f.src} type="button" className={k === i ? 'on' : ''} onClick={() => setI(k)} aria-label={`${k + 1}번째 사진: ${f.c}`} />
        ))}
      </div>
    </div>
  )
}

// 그림 한 장 + 점에서 꺾은선으로 같은 간격의 설명까지 잇는 몸통 (첫 줄은 직선)
function AnnoBody({ a }) {
  const H = AW / a.ratio
  const n = a.terms.length
  const first = 2
  const pitch = n > 1 ? Math.min(9, (H - 8) / (n - 1)) : 0
  const MIN_GAP = 7
  // 설명 높이: 기본은 같은 간격. straight인 항목은 점과 같은 높이에 놓아 선이 곧게 가고, 앞 설명과 겹치면 그만큼 아래로 민다
  const ys = []
  a.terms.forEach((x, i) => ys.push(Math.max(x.straight ? x.y * H : x.at ?? first + i * pitch, i ? ys[i - 1] + Math.max(MIN_GAP, 2.6 + 2.2 * a.terms[i - 1].d.split('\n').length) : 0.8)))
  const anchorY = (i) => ys[i]
  // 꺾이는 세로선 위치: 선끼리 겹치거나 엇갈리지 않게 줄마다 다르게 둔다
  const bend = (i) => {
    const down = anchorY(i) >= a.terms[i].y * H
    const k = n > 1 ? (down ? n - 1 - i : i) / (n - 1) : 0.5
    return AW + AGAP * (0.2 + 0.55 * k)
  }
  return (
    <div className="g-anno" style={{ '--W': `${AW}rem`, '--H': `${H}rem`, '--gap': `${AGAP}rem` }}>
      <Pic className="pic reveal" src={a.img} alt={a.alt} ratio={a.ratio} />
      <svg className="lines reveal" viewBox={`0 0 ${AW + AGAP} ${H}`} aria-hidden="true">
        {a.terms.map((x, i) => {
          const sx = x.near ? x.x * AW : AW - 0.5 // 점은 그림 오른쪽 가장자리에 둬서 선이 그림을 가리지 않게 한다
          const ly = x.y * H
          return (
            <g key={x.q}>
              <path d={Math.abs(anchorY(i) - ly) < 0.05 ? `M${sx} ${ly}H${AW + AGAP - 0.8}` : `M${sx} ${ly}H${bend(i)}V${anchorY(i)}H${AW + AGAP - 0.8}`} />
              <circle cx={sx} cy={ly} r="0.36" />
            </g>
          )
        })}
      </svg>
      {a.terms.map((x, i) => (
        <div key={x.q} className="note reveal" style={{ '--t': `${anchorY(i) - 1}rem`, '--d': `${0.1 * (i + 1)}s` }}>
          <h3>{x.q}</h3>
          <p>{x.d}</p>
        </div>
      ))}
    </div>
  )
}

const Cue = ({ onNext, d = '.3s', children }) => (
  <button type="button" className="scroll-cue reveal" style={{ '--d': d }} onClick={onNext}>
    {children}
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 4v15M6 13l6 6 6-6" />
    </svg>
  </button>
)

// 먼저 알아두기 한 쪽 (그림 한 장)
function Anno({ a, onNext }) {
  return (
    <section className="g-panel" data-label={`${a.title} · ${a.sub}`}>
      <div className="g-inner col">
        <h2 className="g-title reveal">
          {a.title}
          <span className="g-sub">{a.sub}</span>
        </h2>
        <AnnoBody a={a} />
        <Cue onNext={onNext}>{a.next}</Cue>
      </div>
    </section>
  )
}

const next = (e) => e.currentTarget.closest('.g-panel')?.nextElementSibling?.scrollIntoView({ behavior: 'smooth' })

export default function GuidePage(go) {
  const [pages, setPages] = useState([])
  const [cur, setCur] = useState(0)

  // 오른쪽 위 쪽수 표시: 구역 이름을 모으고, 지금 보는 구역을 따라간다
  useEffect(() => {
    const list = [...document.querySelectorAll('.g-panel')]
    setPages(list.map((el) => el.dataset.label || el.querySelector('h2, h3')?.textContent || ''))
    const head = () => parseFloat(getComputedStyle(document.documentElement).fontSize) * 5
    let raf = 0
    const onScroll = () => {
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(() => {
        let k = 0
        list.forEach((el, i) => {
          if (Math.abs(el.offsetTop - head() - scrollY) < Math.abs(list[k].offsetTop - head() - scrollY)) k = i
        })
        setCur(k)
      })
    }
    onScroll()
    addEventListener('scroll', onScroll, { passive: true })
    return () => {
      removeEventListener('scroll', onScroll)
      cancelAnimationFrame(raf)
    }
  }, [])

  const jump = (i) => {
    const el = document.querySelectorAll('.g-panel')[i]
    if (!el) return
    const head = parseFloat(getComputedStyle(document.documentElement).fontSize) * 5
    scrollTo({ top: Math.round(el.offsetTop - head), behavior: 'smooth' })
  }

  // 화면에 들어온 구역만 서서히 나타나게 한다 (다시 올라오면 한 번 더 보인다)
  useEffect(() => {
    const els = document.querySelectorAll('.g-panel .reveal')
    const io = new IntersectionObserver(
      (list) => list.forEach((e) => e.target.classList.toggle('in', e.isIntersecting)),
      { threshold: 0.35 },
    )
    els.forEach((el) => io.observe(el))
    return () => io.disconnect()
  }, [])

  // 휠이나 방향키를 한 번 움직이면 한 화면씩 넘어간다
  useEffect(() => {
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    let busy = false
    let lock = 0
    const targets = () => {
      const head = parseFloat(getComputedStyle(document.documentElement).fontSize) * 5
      const list = [...document.querySelectorAll('.g-panel')].map((el) => Math.round(el.offsetTop - head))
      const end = document.documentElement.scrollHeight - innerHeight
      if (end - list[list.length - 1] > 4) list.push(end)
      return list
    }
    const go = (dir) => {
      const t = targets()
      let i = 0
      t.forEach((y, k) => {
        if (Math.abs(y - scrollY) < Math.abs(t[i] - scrollY)) i = k
      })
      const n = Math.max(0, Math.min(t.length - 1, i + dir))
      if (n === i && Math.abs(t[i] - scrollY) < 4) return
      busy = true
      scrollTo({ top: t[n], behavior: still ? 'auto' : 'smooth' })
      setTimeout(() => (busy = false), still ? 0 : 850)
    }
    const onWheel = (e) => {
      if (e.ctrlKey) return
      e.preventDefault()
      const now = Date.now()
      if (busy || now < lock) {
        lock = now + 200 // 트랙패드의 남은 관성은 무시
        return
      }
      if (Math.abs(e.deltaY) < 6) return
      lock = now + 200
      go(e.deltaY > 0 ? 1 : -1)
    }
    const onKey = (e) => {
      if (e.target.closest?.('button, a, input')) return
      const down = ['ArrowDown', 'PageDown', ' '].includes(e.key)
      const up = ['ArrowUp', 'PageUp'].includes(e.key)
      if (!down && !up) return
      e.preventDefault()
      if (!busy) go(down ? 1 : -1)
    }
    addEventListener('wheel', onWheel, { passive: false })
    addEventListener('keydown', onKey)
    return () => {
      removeEventListener('wheel', onWheel)
      removeEventListener('keydown', onKey)
    }
  }, [])

  return (
    <main className="guide">
      <nav className="g-pager" aria-label="사용법 페이지">
        <p className="count">
          <b>{String(cur + 1).padStart(2, '0')}</b> / {String(pages.length).padStart(2, '0')}
        </p>
        <ul>
          {pages.map((t, i) => (
            <li key={i}>
              <button className={i === cur ? 'on' : ''} onClick={() => jump(i)} aria-label={`${i + 1}쪽 ${t}`} aria-current={i === cur ? 'page' : undefined}>
                <span className="pg-tip">{t}</span>
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <section className="g-panel g-intro" data-label={`${SITE.name}란?`}>
        <div className="g-inner">
          <div className="g-lead">
            <h1 className="reveal" style={{ '--d': '.05s' }}>
              <img src="/logo-full.png" alt={SITE.name} />
              <span>란?</span>
            </h1>
            <p className="statement reveal" style={{ '--d': '.12s' }}>
              가고 싶은 직업으로 향하는 길을 함께 찾아 주는 {SITE.name}
            </p>
            <p className="body reveal" style={{ '--d': '.18s' }}>
              한성대학교 학생을 위한 진로 도우미예요. {SITE.career}에서 학기별 추천 과목과 비교과를 한눈에 보고,<br />검색으로 궁금한 걸 묻고, 역량분석에서 원하는 기업과 내 역량을 비교해요.
            </p>
            <Cue onNext={next} d=".24s">사용법은 아래서 확인해부기</Cue>
          </div>
          <img className="mascot reveal" style={{ '--d': '.15s' }} src="/bugi-guide.png" alt="" />
        </div>
      </section>

      <Anno a={ROAD_TERMS} onNext={next} />
      <Anno a={EC_TERMS} onNext={next} />
      <Anno a={JOB_TERMS} onNext={next} />

      <section className="g-panel" data-label="로그인하면?">
        <div className="g-inner how">
          <div className="g-how-text">
            <p className="g-ask reveal">0. 로그인해야 쓸 수 있어요</p>
            <p className="g-sum reveal" style={{ '--d': '.08s' }}>{DIFF}</p>
            {!go.user && (
              <button type="button" className="g-cta reveal" style={{ '--d': '.14s' }} onClick={go.onLogin}>
                로그인하기
                <Arrow />
              </button>
            )}
            <Cue onNext={next} d=".2s">차근차근 따라해부기</Cue>
          </div>
          <figure className="g-shots how reveal" style={{ '--d': '.15s' }}><Reel frames={LOGIN_FRAMES} alt="로그인" /></figure>
        </div>
      </section>

      {STEPS.map((s, i) => (
        <section className="g-panel" key={s.t}>
          <div className={`g-inner step${s.img2 ? ' duo' : ''}`}>
            <div className="g-text">
              <h3 className="reveal" style={{ '--d': '.06s' }}><span className="no">{i + 1}.</span> {s.t}</h3>
              <p className="reveal" style={{ '--d': '.12s' }}>{s.d}</p>
              {s.cta && go[CTA[s.cta].go] && (
                <button type="button" className="g-cta reveal" style={{ '--d': '.18s' }} onClick={go[CTA[s.cta].go]}>
                  {CTA[s.cta].label}
                  <Arrow />
                </button>
              )}
              <Cue onNext={next} d=".24s">{i < STEPS.length - 1 ? STEPS[i + 1].link : '궁금한 점은 여기서 확인해부기'}</Cue>
            </div>
            <figure className={`g-shots reveal from-right${s.img2 ? ' duo' : ''}`} style={{ '--d': '.15s' }}>
              {s.img2 ? (<>
                <div><Pic src={s.img} alt={`${SITE.career} PDF 저장`} ratio={CAPTURE} /><figcaption>{SITE.career}</figcaption></div>
                <div><Pic src={s.img2} alt="역량분석 PDF 저장" ratio={CAPTURE} /><figcaption>역량분석</figcaption></div>
              </>) : s.frames ? (<Reel frames={s.frames} alt={s.t} />) : (<Pic src={s.img} alt={s.t} ratio={CAPTURE} />)}
            </figure>
          </div>
        </section>
      ))}

      <section className="g-panel" data-label="자주 묻는 질문">
        <div className="g-inner g-faq">
          <div className="g-faq-main">
            <h2 className="g-title reveal">자주 묻는 질문</h2>
            <dl className="g-defs faq">
              {FAQ.map((f, i) => (
                <div key={f.q} className="reveal" style={{ '--d': `${0.05 * i}s` }}>
                  <dt>{f.q}</dt>
                  <dd>{f.a}</dd>
                </div>
              ))}
            </dl>
          </div>
          <img className="g-faq-bugi reveal" style={{ '--d': '.15s' }} src="/guide/bugi-point.png" alt="" />
        </div>
      </section>
    </main>
  )
}
