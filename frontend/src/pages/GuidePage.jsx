import { useEffect, useRef, useState } from 'react'
import { SITE } from '../shared/config/site.js'

// 실제 화면(오른쪽 패널)의 어느 줄을 가리키는지: y는 이미지 높이 기준, x는 이미지 너비 기준 위치
const TERMS = [
  { y: 0.028, x: 0.74, q: `${SITE.feature}란?`, d: '가고 싶은 직업을 고르면 학기마다 들으면 좋을 과목을 길처럼 이어서 보여 주는 나만의 로드맵이에요.' },
  { y: 0.2, x: 0.33, q: '추천 트랙이란?', d: '직업과 가장 잘 맞는 전공 트랙(트랙 2개 또는 학과 1개) 조합이에요. 맨 위 파란색이 가장 추천하는 트랙이고, 로그인하면 내 트랙도 바로 밑에 보여요.' },
  { y: 0.471, x: 0.32, q: '졸업학점이란?', d: '이미 이수한 학점과 고른 과목의 학점을 더해, 졸업에 필요한 130학점 중 얼마나 선택했는지 알려 줘요.' },
  { y: 0.674, x: 0.47, q: '직무역량 · NCS란?', d: 'NCS는 직업마다 필요한 능력을 단위로 나눈 국가직무능력표준이에요. 고른 과목이 그 능력을 얼마나 채우는지 숫자로 보여 줘요.' },
]

// 먼저 알아두기: 이미지 크기(rem)와 설명 간격. CSS의 --H, --W, --gap과 같은 값이어야 한다
const AH = 45
const AW = AH * 0.476
const AGAP = 9
const APITCH = 12
const anchorY = (i) => TERMS[0].y * AH + i * APITCH // 설명 제목 높이 (첫 줄은 직선, 나머지는 같은 간격)

const FAQ = [
  { q: '로그인 없이도 쓸 수 있나요?', a: '네, 헤더의 상상로드에서 로그인 없이 바로 쓸 수 있어요. 대신 선택한 내용이 저장되지 않으니 마지막에 PDF로 저장해 두세요.' },
  { q: '로그인하면 무엇이 달라지나요?', a: '내 수강 기록이 반영돼요. 이미 들은 학기는 이수 완료로 표시되고, 고른 직업과 과목은 자동으로 저장돼서 다시 들어와도 그대로예요.' },
  { q: '직업이나 트랙을 바꾸려면 어떻게 하나요?', a: '상상로드 오른쪽 패널의 직업 바꾸기를 누르면 돼요. 직업이 바뀌면 그 직업에 맞는 추천 트랙과 과목으로 다시 그려져요.' },
  { q: 'PDF는 어떻게 저장하나요?', a: '상상로드 화면 위쪽의 PDF로 저장 버튼을 누르면 학기별 과목과 졸업학점, 직무역량이 담긴 PDF 파일이 내려받아져요.' },
  { q: '검색에는 무엇을 물어볼 수 있나요?', a: '홈 화면의 검색창이나 상단바의 검색에서, 과목, 트랙, 직업, 졸업학점처럼 진로와 수강에 관한 질문을 말하듯 물어보면 돼요. 예) 웹 개발자가 되려면 2학년 때 뭘 들어야 할까?' },
]

// 사용법 단계 데이터: t=제목, d=설명, tip=상상부기 한마디(+손이 누를 곳 dot),
//   scenes=영상처럼 이어지는 장면 / imgs=한 장짜리 그림 / blank=사진 준비 전 빈칸(ratio=칸 비율)
// 사진이 생기면 blank를 지우고 imgs나 scenes를 넣으면 된다. 순서와 문구는 이 배열에서 바꾼다.
const BLANK = 1.9

const LOGIN = {
  t: '로그인하기',
  d: '헤더 오른쪽 위의 로그인 버튼을 누르고 아이디와 비밀번호를 입력해요. 로그인하면 내 수강 기록이 반영되고, 선택한 내용이 자동으로 저장돼요.',
  imgs: [{ src: '/guide/g-login.jpg', cap: '아이디와 비밀번호로 로그인', narrow: true }],
  tip: { say: '아이디와 비밀번호를 넣고 로그인을 눌러요!', dot: [0.5, 0.77] },
}

const START = {
  t: '상상로드 시작하기',
  d: '상상로드 시작하기를 누르면 희망 직업으로 시작할지, 전공·트랙으로 시작할지 고를 수 있어요. 직업으로 시작하면 어울리는 트랙 조합을, 트랙으로 시작하면 어울리는 직업을 카드로 보여 줘요. 마음에 드는 카드를 누르면 로드맵이 만들어져요.',
  blank: true,
  ratio: BLANK,
  tip: { say: '직업부터 갈까요, 트랙부터 갈까요?' },
}

// 과목 고르기 + 결과 패널 + 나의 비교과(아래로 내려가면 오른쪽 패널이 비교과 기준으로 바뀐다)
const WORK_TAIL = '오른쪽 패널에서 졸업학점, 직무역량, 추천 트랙이 과목에 따라 바뀌는 걸 볼 수 있어요. 학기 아래로 내려가면 나의 비교과가 나오고, 오른쪽 패널도 비교과 점수와 유형 보기로 바뀌어요.'

const WORK_LOGIN = {
  t: '과목 고르고 결과 보기',
  d: '이미 들은 학기는 이수 완료로 고정되고 남은 학기만 고를 수 있어요. 과목을 누르면 내 로드맵에 담기고, 학기 이름을 누르면 크게 보면서 과목 설명과 관련 직무를 볼 수 있어요. ' + WORK_TAIL,
  scenes: [
    { src: '/guide/g-roadmap.jpg', dot: [0.19, 0.465] },
    { src: '/guide/g-detail.jpg', dot: [0.125, 0.355] },
  ],
  ratio: 1400 / 729,
  cap: '학기 카드를 누르면 크게 열리고, 관련 직무에 마우스를 올리면 상세보기',
  tip: { say: '학기를 고르고, 오른쪽 숫자가 바뀌는 걸 봐요!' },
  cta: true, // 핵심 사용법을 본 뒤라 여기에도 '진로로드맵 만들러 가기' 버튼을 둔다 (마지막 단계에는 항상 있다)
}

const WORK_GUEST = {
  t: '과목 고르고 결과 보기',
  d: '이수 완료 학기가 없어서 1-1부터 4-2까지 8학기를 모두 고를 수 있어요. 과목을 누르면 담기고, 학기 이름을 누르면 크게 볼 수 있어요. ' + WORK_TAIL,
  imgs: [{ src: '/guide/g-guest.jpg', cap: '모든 학기에서 과목 고르기' }],
  tip: { say: '과목 이름을 누르면 내 로드맵에 담겨요!', dot: [0.12, 0.19] },
  cta: true,
}

const SAVE = (first, last) => ({
  t: 'PDF로 저장하기',
  d: '화면 위쪽의 PDF로 저장 버튼을 누르면 내가 고른 과목과 졸업학점, 직무역량, 추천 트랙이 한 장에 담긴 PDF가 내려받아져요. 상담이나 친구에게 보여 줄 때 좋아요.' + last,
  scenes: [
    { src: '/guide/g-pdfbtn.png', dot: [0.775, 0.111] },
    { src: first, toast: 'PDF로 저장됐어요 ✓' },
  ],
  ratio: 1920 / 910,
  cap: 'PDF로 저장 버튼을 누르면 한 장짜리 PDF가 저장돼요',
  tip: { say: '버튼 한 번이면 한 장에 다 담겨요!' },
})

const SEARCH = {
  t: '검색으로 물어보기',
  d: '홈 화면의 검색창이나 상단바의 검색에서, 어디서든 궁금한 걸 말하듯 물어보세요. 과목, 트랙, 직업, 졸업학점을 길부기가 카드로 찾아 줘요.',
  blank: true,
  ratio: BLANK,
  tip: { say: '홈에서든 상단바에서든, 궁금하면 바로 물어봐요!' },
}

const JOBANALYSIS = {
  t: '직무분석',
  d: '헤더의 직무분석에서 내 역량을 3D 도시로 볼 수 있어요. 기업을 고르면 요구 역량과 비교해서 부족한 역량과 필요한 자격증을 알려 줘요.',
  blank: true,
  ratio: BLANK,
  tip: { say: '내 역량이 어느 기업에 맞는지 볼까요?' },
}

const MODES = {
  login: {
    label: '로그인하고 쓰기',
    sum: '내 수강 기록이 반영돼요. 이미 들은 학기는 이수 완료로 고정되고, 남은 학기만 짜요. 선택은 자동으로 저장돼요.',
    steps: [LOGIN, START, WORK_LOGIN, SAVE('/guide/g-saved.jpg', ' 선택은 자동으로 저장되지만 PDF로 받아 두면 언제든 꺼내 볼 수 있어요.'), SEARCH, JOBANALYSIS],
  },
  guest: {
    label: '로그인 없이 쓰기',
    sum: '1-1부터 4-2까지 8학기를 처음부터 짜 봐요. 선택한 내용은 저장되지 않으니, 마지막에 PDF로 저장해 두세요.',
    steps: [START, WORK_GUEST, SAVE('/guide/g-saved-guest.jpg', ' 새로고침하거나 창을 닫으면 선택이 사라지니 꼭 저장해 두세요.'), SEARCH, JOBANALYSIS],
  },
}

// 손과 퍼지는 링: 눌러야 할 곳을 가리킨다 (dot: 그림 크기 대비 [가로, 세로] 0~1)
function Tap({ dot }) {
  return (
    <span className="g-tap" style={{ left: `${dot[0] * 100}%`, top: `${dot[1] * 100}%` }} aria-hidden="true">
      <i className="ring" />
      <svg viewBox="0 0 24 24">
        <path d="M9 11V4.5a1.5 1.5 0 0 1 3 0V10h.5V8.5a1.5 1.5 0 0 1 3 0V11h.5v-.5a1.5 1.5 0 0 1 3 0V16c0 3-2 5-5 5h-1.5c-2 0-3.2-.8-4.2-2.2L4.6 14.8a1.5 1.5 0 0 1 2.3-1.9L9 15z" />
      </svg>
    </span>
  )
}

// 영상처럼 장면이 이어지는 그림: 장면마다 손이 누르고 → 부드럽게 다음 장면으로. 화면에 보일 때만 재생하고, 마우스를 올리거나 버튼을 누르면 멈춘다.
function SceneShot({ scenes, ratio, cap }) {
  const [i, setI] = useState(0)
  const [paused, setPaused] = useState(false)
  const [hover, setHover] = useState(false)
  const [seen, setSeen] = useState(false)
  const box = useRef(null)
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches
  const play = seen && !paused && !hover && !still

  useEffect(() => {
    const io = new IntersectionObserver(([e]) => setSeen(e.isIntersecting), { threshold: 0.4 })
    io.observe(box.current)
    return () => io.disconnect()
  }, [])
  useEffect(() => {
    if (!seen) setI(0) // 구역을 벗어났다가 돌아오면 처음 장면부터
  }, [seen])
  useEffect(() => {
    if (!play) return
    const t = setTimeout(() => setI((n) => (n + 1) % scenes.length), scenes[i].ms ?? 1700)
    return () => clearTimeout(t)
  }, [play, i, scenes])

  return (
    <figure className="scene">
      <div ref={box} className="g-scene" style={{ '--r': ratio }} onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)}>
        {scenes.map((sc, k) => (
          <div key={sc.src} className={`sc${k === i ? ' on' : ''}`}>
            <img src={sc.src} alt={k === 0 ? cap : ''} loading="lazy" />
            {k === i && sc.toast && <span className="g-toast">{sc.toast}</span>}
            {k === i && sc.dot && <Tap dot={sc.dot} />}
          </div>
        ))}
        {!still && (
          <button type="button" className="g-pp" onClick={() => setPaused((v) => !v)} aria-label={paused ? '재생' : '일시정지'}>
            {paused ? '▶' : '❚❚'}
          </button>
        )}
        <span className="g-sdots" aria-hidden="true">
          {scenes.map((sc, k) => (
            <i key={sc.src} className={k === i ? 'on' : ''} />
          ))}
        </span>
      </div>
      <figcaption>{cap}</figcaption>
    </figure>
  )
}

const next = (e) => e.currentTarget.closest('.g-panel')?.nextElementSibling?.scrollIntoView({ behavior: 'smooth' })

export default function GuidePage({ onRoadmap, onTour }) {
  const [mode, setMode] = useState('login')
  const m = MODES[mode]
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
  }, [mode])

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
  }, [mode])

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
      <section className="g-panel g-intro" data-label="한성길부기란?">
        <div className="g-inner">
          <div className="g-lead">
            <h1 className="reveal" style={{ '--d': '.08s' }}>
              <img src="/logo-full.png" alt={SITE.name} />
              <span>란?</span>
            </h1>
            <p className="statement reveal" style={{ '--d': '.16s' }}>
              가고 싶은 직업으로 향하는 길을 보여주는 {SITE.feature}
            </p>
            <p className="body reveal" style={{ '--d': '.24s' }}>
              {SITE.feature}는 한성대학교 학생을 위한 진로로드맵이에요. 직업이나 트랙을 고르면 1학년 1학기부터 4학년 2학기까지 어떤 과목을 들으면 좋을지 길처럼 이어서 보여 줘요. 과목을 고를 때마다 졸업학점과 직무역량이 바로 바뀌고, 검색과 직무분석으로 더 깊이 알아볼 수 있어요.
            </p>
            {onTour && (
              <button className="g-cta reveal" style={{ '--d': '.28s' }} onClick={onTour}>
                상상로드 튜토리얼 다시 보기
              </button>
            )}
            <button
              className="scroll-cue reveal"
              style={{ '--d': '.32s' }}
              onClick={next}
            >
              사용법은 아래서 확인해부기
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 4v15M6 13l6 6 6-6" />
              </svg>
            </button>
          </div>
          <img className="mascot reveal" style={{ '--d': '.2s' }} src="/bugi-guide.png" alt="" />
        </div>
      </section>

      <section className="g-panel g-terms">
        <div className="g-inner col">
          <h2 className="g-title reveal">먼저 알아두기</h2>
          <div className="g-anno">
            <img className="pic reveal" src="/guide/g-terms.jpg" alt="상상로드 오른쪽 패널" />
            <svg className="lines reveal" viewBox={`0 0 ${AW + AGAP} ${AH}`} aria-hidden="true">
              {TERMS.map((x, i) => {
                const sx = x.x * AW + 0.9
                const ly = x.y * AH
                const bx = AW + AGAP * 0.45
                return (
                  <g key={x.q}>
                    <path d={`M${sx} ${ly}H${bx}V${anchorY(i)}H${AW + AGAP - 0.8}`} />
                    <circle cx={sx} cy={ly} r="0.42" />
                  </g>
                )
              })}
            </svg>
            {TERMS.map((x, i) => (
              <div key={x.q} className="note reveal" style={{ '--t': `${anchorY(i) - 1.5}rem`, '--d': `${0.12 * (i + 1)}s` }}>
                <h3>{x.q}</h3>
                <p>{x.d}</p>
              </div>
            ))}
          </div>
          <button className="scroll-cue reveal" style={{ '--d': '.4s' }} onClick={next}>
            이제 사용법을 알아부기
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 4v15M6 13l6 6 6-6" />
            </svg>
          </button>
        </div>
      </section>

      <section className="g-panel" data-label="어떻게 쓰고 싶어요?">
        <div className="g-inner how">
          <div className="g-how-text">
            <p className="g-ask reveal" style={{ '--d': '.08s' }}>어떻게 쓰고 싶어요?</p>
            <div className="g-tabs reveal" style={{ '--d': '.16s' }} role="tablist">
              {Object.entries(MODES).map(([k, v]) => (
                <button key={k} role="tab" aria-selected={mode === k} className={mode === k ? 'on' : ''} onClick={() => setMode(k)}>
                  {v.label}
                </button>
              ))}
            </div>
            <p className="g-sum reveal" style={{ '--d': '.24s' }} key={mode}>{m.sum}</p>
            <button className="scroll-cue reveal" style={{ '--d': '.32s' }} onClick={next}>
              차근차근 따라해부기
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 4v15M6 13l6 6 6-6" />
              </svg>
            </button>
          </div>
          <img className="g-how-bugi reveal" style={{ '--d': '.2s' }} key={mode} src={mode === 'login' ? '/bugi-map.png' : '/bugi-closed.png'} alt="" />
        </div>
      </section>

      {m.steps.map((s, i) => (
        <section className="g-panel" key={mode + s.t}>
          <div className="g-inner step">
            <div className="g-text">
              <span className="no reveal">{String(i + 1).padStart(2, '0')}</span>
              <h3 className="reveal" style={{ '--d': '.08s' }}>{s.t}</h3>
              <p className="reveal" style={{ '--d': '.16s' }}>{s.d}</p>
              {s.tip && (
                <div className="g-say reveal" style={{ '--d': '.24s' }}>
                  <img src="/guide/bugi-teach.png" alt="" />
                  <p>{s.tip.say}</p>
                </div>
              )}
              <button className="scroll-cue reveal" style={{ '--d': '.24s' }} onClick={next}>
                {i < m.steps.length - 1 ? `다음은 ${m.steps[i + 1].t}` : '궁금한 점은 여기서 확인해부기'}
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 4v15M6 13l6 6 6-6" />
                </svg>
              </button>
              {(s.cta || i === m.steps.length - 1) && onRoadmap && (
                <button className="g-cta reveal" style={{ '--d': '.32s' }} onClick={onRoadmap}>
                  진로로드맵 만들러 가기
                </button>
              )}
            </div>
            {s.blank && (
              <div className="g-shots reveal from-right" style={{ '--d': '.2s' }}>
                <figure className="scene">
                  <div className="g-blank" style={{ '--r': s.ratio }}>사진 준비 중</div>
                </figure>
              </div>
            )}
            {(s.imgs || s.scenes) && (
              <div className={`g-shots reveal from-right${s.imgs?.[0].narrow ? ' narrow' : ''}`} style={{ '--d': '.2s' }}>
                {s.scenes && <SceneShot key={mode + s.t} scenes={s.scenes} ratio={s.ratio} cap={s.cap} />}
                {s.imgs?.map((im, k) => (
                  <figure key={im.src}>
                    <div className="g-imgwrap">
                      <img src={im.src} alt={im.cap} loading="lazy" />
                      {k === 0 && s.tip?.dot && <Tap dot={s.tip.dot} />}
                    </div>
                    <figcaption>{im.cap}</figcaption>
                  </figure>
                ))}
              </div>
            )}
          </div>
        </section>
      ))}

      <section className="g-panel">
        <div className="g-inner col">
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
      </section>
    </main>
  )
}
