import { useEffect, useRef, useState } from 'react'
import { SITE } from '../shared/config/site.js'

// 먼저 알아두기: 실제 화면 한 장 + 줄마다 이어 붙인 설명
//   img=그림, ratio=그림 가로/세로, pitch=설명 사이 간격(rem), terms: y·x는 그림 크기 대비 점 위치(0~1), q=제목, d=설명
//   그림은 로그인 화면(데모 계정)을 캡처한 것. 화면이 바뀌면 다시 찍고 ratio와 점 위치를 맞춘다
const ROAD_TERMS = {
  title: '먼저 알아두기',
  tab: '교과',
  img: '/guide/g-terms.jpg',
  alt: `${SITE.feature} 오른쪽 패널`,
  ratio: 578 / 967,
  pitch: 12,
  terms: [
    { y: 0.043, x: 0.24, q: '선택한 직업이란?', d: `로드맵을 만든 직업이에요. 위쪽 메뉴의 ${SITE.feature}를 누르면 다른 직업으로 바꿀 수 있어요.` },
    { y: 0.2, x: 0.2, q: '추천 트랙이란?', d: "직업과 가장 잘 맞는 전공 트랙 조합이에요. 아래에 '내 트랙'도 함께 보여요." },
    // 점 오른쪽에 글자가 있는 줄은 글자 끝(또는 그림 오른쪽 끝)에 점을 둬서 선이 글자를 지나가지 않게 한다
    { y: 0.459, x: 0.93, q: '취득학점 · 비교과 점수란?', d: '고른 과목으로 졸업 130학점을 얼마나 채우는지와, 지금까지 쌓은 비교과 점수를 보여 줘요.' },
    { y: 0.776, x: 1, q: '직무역량 · NCS란?', d: "직업에 필요한 능력 기준이에요. '○과목'을 누르면 그 능력을 채우는 과목이 강조돼요." },
  ],
  next: '직무분석도 알아두기',
}

// 비교과 사이드바 (상상로드에서 아래로 내려가 '나의 비교과'를 볼 때 오른쪽 패널). 먼저 알아두기 구역에서 상상로드 그림과 나란히 보인다. 그림은 실제 화면 캡처를 위쪽(직업·트랙)을 잘라 쓴 것
//   나중에 고화질 캡처로 바꾸면 ratio와 점 위치(x, y)를 다시 맞춘다
const EC_TERMS = {
  title: '먼저 알아두기',
  tab: '비교과',
  img: '/guide/g-ec-terms.png',
  alt: '나의 비교과 오른쪽 패널',
  ratio: 347 / 462,
  pitch: 12.5,
  terms: [
    { y: 0.037, x: 0.87, q: '취득 비교과 점수란?', d: '지금까지 쌓은 비교과 점수예요. 목표 800점 중 몇 점인지, 이수한 프로그램이 몇 개인지 함께 보여 줘요.' },
    { y: 0.288, x: 0.99, q: '직업공통능력이란?', d: '직업에 공통으로 필요한 능력이에요. 능력을 누르면 아래 비교과 영역에서 그 능력의 칸으로 이동해요.' },
    { y: 0.416, x: 0.93, q: '능력 옆 숫자란?', d: '그 능력을 채울 수 있는 프로그램 수예요. 이미 이수한 프로그램은 빼고 세요.' },
    { y: 0.829, x: 0.5, q: '비교과 유형 보는 법', d: '프로그램은 학습역량강화·전공역량강화·진로·취업지원·상담·심리지원 네 유형이에요. 배지를 누르면 그 유형만 또렷하게 보여요.' },
  ],
  next: '직무분석도 알아두기',
}

const JOB_TERMS = {
  title: '먼저 알아두기',
  sub: '직무분석',
  img: '/guide/g-ja-terms.jpg',
  alt: '직무분석 기업 비교 화면',
  ratio: 1446 / 1789,
  pitch: 9.5,
  terms: [
    { y: 0.121, x: 0.63, q: '요구 자격증이란?', d: '기업이 원하는 자격증이에요. 체크 표시가 붙은 건 이미 가진 자격증이에요.' },
    { y: 0.172, x: 0.99, q: '역량 비교 차트란?', d: '파란 선은 나의 수준, 점선은 기업이 원하는 수준이에요. 초록은 충족, 분홍은 부족한 역량이에요.' },
    { y: 0.532, x: 0.99, q: '종합 충족률이란?', d: '기업이 원하는 역량을 내가 얼마나 채웠는지 한 숫자로 보여 줘요.' },
    { y: 0.612, x: 0.99, q: '길부기 한마디란?', d: '가장 부족한 역량과 먼저 도전하면 좋은 자격증을 알려 줘요.' },
    { y: 0.745, x: 0.99, q: '추천 기업 · 부기픽이란?', d: '내 역량과 잘 맞는 기업 목록이에요. 부기픽은 길부기가 특히 추천하는 기업이에요.' },
  ],
  next: '이제 사용법을 알아부기',
}

// 그림 높이(rem)와 그림·설명 사이 간격. CSS의 --H, --gap과 같은 값이어야 한다
const AH = 45
const AGAP = 9

const FAQ = [
  { q: '로그인 없이도 쓸 수 있나요?', a: '아니요, 서비스는 로그인해야 쓸 수 있어요. 로그인하면 내 수강 기록과 트랙이 반영되고, 고른 과목도 저장돼요.' },
  { q: '직업이나 트랙을 바꾸려면 어떻게 하나요?', a: `위쪽 메뉴의 ${SITE.feature}를 누르면 시작 화면이 다시 열려요.` },
  { q: '튜토리얼을 다시 보려면 어떻게 하나요?', a: `${SITE.feature} 시작 화면 아래의 튜토리얼 보기를 누르세요.` },
  { q: '검색에는 무엇을 물어볼 수 있나요?', a: '궁금한 건 뭐든 편하게 물어보세요. 과목, 트랙, 직업, 졸업학점, 비교과까지 말하듯 물어보면 돼요.' },
]

// 사용법 단계 데이터: t=제목, d=설명, tip=상상부기 한마디(+손이 누를 곳 dot),
//   scenes=영상처럼 이어지는 장면 / imgs=한 장짜리 그림 / blank=사진 준비 전 빈칸(ratio=칸 비율)
// 사진이 생기면 blank를 지우고 imgs나 scenes를 넣으면 된다. 순서와 문구는 이 배열에서 바꾼다.
const BLANK = 1.9

// 핵심 기능: 직업 → 트랙 조합 / 트랙·학과 → 직업 추천. 영상처럼 만들 예정이라 왼쪽·오른쪽 사진 두 장 자리(blank: 2)만 잡아 둔다
//   사진이 생기면 blank를 지우고 scenes(영상처럼 이어지는 장면)나 imgs를 넣는다. 자리 비율은 ratio(가로/세로)
const START = {
  t: `${SITE.feature} 시작하기`,
  d: '희망 직업을 고르면 맞는 트랙 조합을, 트랙이나 학과를 고르면 어울리는 직업을 추천해요. 추천 카드를 고르면 로드맵이 만들어져요.',
  key: true, // 제목을 크게
  blank: 2, // 사진 자리 개수(왼쪽·오른쪽)
  ratio: 4 / 3,
  tip: { say: '직업부터 갈까요, 트랙부터 갈까요?' },
  cta: 'roadmap',
}

// 추천 과목 보기 + 골라 담아 계획 짜기 + 학점 계산
const WORK = {
  t: '추천 과목으로 계획 짜기',
  d: '로드맵의 추천 과목을 누르면 과목 설명과 관련 직무 같은 정보를 볼 수 있어요. 과목을 골라 담으면 나만의 계획이 되고, 학점도 바로 계산돼요.',
  scenes: [
    { src: '/guide/g-roadmap.jpg', dot: [0.19, 0.465] },
    { src: '/guide/g-detail.jpg', dot: [0.125, 0.355] },
  ],
  ratio: 1400 / 729,
  cap: '학기 카드를 누르면 크게 열리고, 아래로 내려가면 나의 비교과를 확인할 수 있어요',
  tip: { say: '과목을 눌러 담아봐요!' },
}

// 나의 비교과: 로드맵 아래로 내려가면 나온다 (사진이 생기면 blank 대신 imgs: [{ src: '/guide/g-ec.jpg', cap }]를 넣는다)
const EXTRA = {
  t: '비교과 찾고 신청하기',
  d: '로드맵 아래로 내려가면 직무역량별로 도움이 되는 비교과 프로그램이 모여 있어요. 마우스를 올리면 일정과 설명이 나오고, 신청하러 가기를 누르면 프로그램 사이트에서 바로 신청할 수 있어요.',
  blank: true,
  ratio: BLANK,
  tip: { say: '과목 밖에서도 역량을 쌓아요!' },
}

// 로드맵과 직무역량 분석 결과를 PDF로 남겨 자기소개서·면접·학업 계획에 쓴다 (직무분석 PDF 저장은 추가 예정)
const SAVE = {
  t: 'PDF로 저장하기',
  d: '내 로드맵과 직무역량 분석 결과를 PDF로 저장할 수 있어요. 자기소개서나 면접 준비, 학업 계획을 세울 때 그대로 꺼내 쓸 수 있어요.',
  scenes: [
    { src: '/guide/g-pdfbtn.png', dot: [0.775, 0.111] },
    { src: '/guide/g-saved.jpg', toast: 'PDF로 저장됐어요 ✓' },
  ],
  ratio: 1920 / 910,
  cap: 'PDF로 저장 버튼을 누르면 한 장짜리 PDF가 저장돼요',
  tip: { say: '자소서에 바로 활용!' },
}

const SEARCH = {
  t: '검색으로 물어보기',
  link: '검색으로 물어부기', // 앞 단계의 '아래로' 링크에만 쓰는 문구 (제목은 t)
  d: '궁금한 건 뭐든 편하게 물어보세요. 과목, 트랙, 직업, 졸업학점을 말하듯 물어보면 추천 과목·비교과·직업 카드로 답해 줘요. 이어서 물어보기와 최근 질문으로 대화를 이어 가요.',
  blank: true,
  ratio: BLANK,
  tip: { say: '궁금하면 바로 물어봐요!' },
  cta: 'search',
}

const JOBANALYSIS = {
  t: '기업과 내 역량 비교하기',
  d: '추천 기업을 고르면 내 역량과 기업이 원하는 역량을 비교해 충족률, 부족한 역량, 필요한 자격증을 알려 줘요.',
  blank: true,
  ratio: BLANK,
  tip: { say: '내게 맞는 기업은?' },
  cta: 'job',
}

// 단계 끝 바로가기 버튼: cta 값 → 문구와 누르면 갈 곳(GuidePage의 prop 이름)
const CTA = {
  roadmap: { label: '진로로드맵 만들러 가기', go: 'onRoadmap' },
  search: { label: '검색 하러 가기', go: 'onSearch' },
  job: { label: '직무 분석 결과 보러가기', go: 'onJobAnalysis' },
}

// 사용법은 누구나 볼 수 있지만 서비스 기능은 로그인해야 쓸 수 있다. 그림은 로그인 화면 기준
const STEPS = [START, WORK, EXTRA, SEARCH, JOBANALYSIS, SAVE]
const DIFF = '이 서비스는 로그인해야 쓸 수 있어요. 로그인하면 내 수강 기록과 트랙, 비교과가 반영되고, 고른 과목이 이 브라우저에 저장돼요. 직무분석도 내 역량으로 보여 줘요.'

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

// 마우스 휠 아이콘: 둥근 상자 없이 윤곽선만. 바퀴가 움직이고 화살표가 아래로 흐른다 (아래로 스크롤한다는 뜻)
function Scroll() {
  return (
    <span className="g-scroll" aria-hidden="true">
      <svg viewBox="0 0 24 40">
        <path className="body" d="M12 2c-4.4 0-7 2.6-7 7v12c0 4.4 2.6 7 7 7s7-2.6 7-7V9c0-4.4-2.6-7-7-7z" />
        <path className="wheel" d="M12 7v5" />
        <path className="arr a1" d="M7.5 31l4.5 4 4.5-4" />
        <path className="arr a2" d="M7.5 35l4.5 4 4.5-4" />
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
          <div key={sc.src ?? sc.id} className={`sc${k === i ? ' on' : ''}${sc.up ? ' up' : ''}`}>
            {sc.src ? <img src={sc.src} alt={k === 0 ? cap : ''} loading="lazy" /> : <div className="sc-blank">사진 준비 중</div>}
            {k === i && sc.scroll && <Scroll />}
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
            <i key={sc.src ?? sc.id} className={k === i ? 'on' : ''} />
          ))}
        </span>
      </div>
    </figure>
  )
}

// 그림 한 장 + 점에서 꺾은선으로 같은 간격의 설명 제목까지 잇는 몸통 (첫 줄은 직선)
function AnnoBody({ a }) {
  const W = AH * a.ratio
  const anchorY = (i) => a.terms[0].y * AH + i * a.pitch
  // 꺾이는 세로선 위치: 선끼리 겹치거나 엇갈리지 않게 줄마다 다르게 둔다
  //   아래로 꺾이는 선은 위쪽 줄일수록 오른쪽, 위로 꺾이는 선은 아래쪽 줄일수록 오른쪽
  const n = a.terms.length
  const bend = (i) => {
    const down = anchorY(i) >= a.terms[i].y * AH
    const k = n > 1 ? (down ? n - 1 - i : i) / (n - 1) : 0.5
    return W + AGAP * (0.2 + 0.55 * k)
  }
  return (
    <div className="g-anno" style={{ '--W': `${W}rem` }}>
      <img className="pic reveal" src={a.img} alt={a.alt} />
      <svg className="lines reveal" viewBox={`0 0 ${W + AGAP} ${AH}`} aria-hidden="true">
        {a.terms.map((x, i) => {
          const sx = x.x * W + 0.9
          const ly = x.y * AH
          const bx = bend(i)
          return (
            <g key={x.q}>
              <path d={`M${sx} ${ly}H${bx}V${anchorY(i)}H${W + AGAP - 0.8}`} />
              <circle cx={sx} cy={ly} r="0.42" />
            </g>
          )
        })}
      </svg>
      {a.terms.map((x, i) => (
        <div key={x.q} className="note reveal" style={{ '--t': `${anchorY(i) - 1.5}rem`, '--d': `${0.12 * (i + 1)}s` }}>
          <h3>{x.q}</h3>
          <p>{x.d}</p>
        </div>
      ))}
    </div>
  )
}

const CueButton = ({ onNext, children }) => (
  <button className="scroll-cue reveal" style={{ '--d': '.4s' }} onClick={onNext}>
    {children}
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 4v15M6 13l6 6 6-6" />
    </svg>
  </button>
)

// 먼저 알아두기 제목: 큰 제목 + 세로선 + 연한 회색 부제목 (상상로드·직무분석 구역이 같은 크기로 쓴다)
const TermsTitle = ({ title, sub }) => (
  <h2 className="g-title reveal">
    {title}
    {sub && <span className="g-sub">{sub}</span>}
  </h2>
)

// 먼저 알아두기 한 쪽
function Anno({ a, onNext }) {
  return (
    <section className="g-panel g-terms" data-label={a.sub ? `${a.title} · ${a.sub}` : a.title}>
      <div className="g-inner col">
        <TermsTitle title={a.title} sub={a.sub} />
        <div className="g-fit solo">
          <AnnoBody a={a} />
        </div>
        <CueButton onNext={onNext}>{a.next}</CueButton>
      </div>
    </section>
  )
}

// 먼저 알아두기 한 쪽에 그림 여러 장을 나란히 (상상로드 | 비교과). 칸마다 작은 이름표를 달고 같은 비율로 줄여 보인다
function AnnoPair({ title, sub, list, next: nextLabel, onNext }) {
  return (
    <section className="g-panel g-terms" data-label={sub ? `${title} · ${sub}` : title}>
      <div className="g-inner col">
        <TermsTitle title={title} sub={sub} />
        <div className="g-pair">
          {list.map((a) => (
            <div key={a.tab} className="g-pair-col">
              <p className="g-pair-name reveal">{a.tab}</p>
              <div className="g-fit">
                <AnnoBody a={a} />
              </div>
            </div>
          ))}
        </div>
        <CueButton onNext={onNext}>{nextLabel}</CueButton>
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

  // 구역 사이 빈 공간에서 스크롤이 멈추면 내용이 가장 많이 보이는 구역의 시작으로 부드럽게 붙는다 (움직이는 중에는 건드리지 않아 일반 스크롤 그대로)
  //   구역 시작(화면보다 긴 구역은 끝도)으로만 붙고, 화면보다 긴 구역 안을 읽는 중에는 그대로 둔다
  useEffect(() => {
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches
    let timer = 0
    let anim = 0
    // 브라우저 기본 smooth는 느려서 직접 짧게(0.28초) 움직인다. 사용자가 다시 휠·터치·키를 쓰면 바로 멈춘다
    const glide = (to) => {
      cancelAnimationFrame(anim)
      const root = document.documentElement
      root.style.scrollSnapType = 'none' // 움직이는 동안은 CSS 끌어당김이 끼어들지 않게
      const from = scrollY
      const t0 = performance.now()
      const ms = 280
      const step = (now) => {
        const k = Math.min(1, (now - t0) / ms)
        scrollTo(0, from + (to - from) * (1 - Math.pow(1 - k, 3)))
        if (k < 1) anim = requestAnimationFrame(step)
        else root.style.scrollSnapType = ''
      }
      anim = requestAnimationFrame(step)
    }
    const stop = () => {
      cancelAnimationFrame(anim)
      document.documentElement.style.scrollSnapType = ''
    }
    const settle = () => {
      const html = document.documentElement
      const head = parseFloat(getComputedStyle(html).fontSize) * 5
      const panels = [...document.querySelectorAll('.g-panel')]
      if (!panels.length) return
      const y0 = scrollY
      // 붙을 수 있는 위치: 구역 시작(헤더 아래에 구역 맨 위), 화면보다 긴 구역은 그 끝(구역 맨 아래가 화면 맨 아래)도
      const last = panels[panels.length - 1]
      if (y0 > last.offsetTop - head + 4) return // 마지막 구역 아래(푸터)는 그대로
      const spots = []
      for (const el of panels) {
        const start = Math.round(el.offsetTop - head)
        const end = Math.round(el.offsetTop + el.offsetHeight - innerHeight)
        if (end > start + 4 && y0 >= start - 4 && y0 <= end + 4) return // 화면보다 긴 구역 안을 읽는 중이면 그대로
        spots.push(start)
        if (end > start + 4) spots.push(end)
      }
      let best = spots[0]
      spots.forEach((y) => {
        if (Math.abs(y - y0) < Math.abs(best - y0)) best = y
      })
      if (Math.abs(best - y0) <= 4) return
      if (still) scrollTo({ top: best, behavior: 'auto' })
      else glide(best)
    }
    const onScroll = () => {
      clearTimeout(timer)
      timer = setTimeout(settle, 70) // 멈춘 뒤 기다리는 시간
    }
    addEventListener('scroll', onScroll, { passive: true })
    addEventListener('wheel', stop, { passive: true })
    addEventListener('touchstart', stop, { passive: true })
    addEventListener('keydown', stop)
    return () => {
      removeEventListener('scroll', onScroll)
      removeEventListener('wheel', stop)
      removeEventListener('touchstart', stop)
      removeEventListener('keydown', stop)
      clearTimeout(timer)
      stop()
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
              가고 싶은 직업으로 향하는 길을 함께 찾아 주는 {SITE.name}
            </p>
            <p className="body reveal" style={{ '--d': '.24s' }}>
              한성대학교 학생을 위한 진로 도우미예요. {SITE.feature}로 학기별 추천 과목을 길처럼 보고, 검색으로 궁금한 걸 묻고, 직무분석으로 원하는 기업과 내 역량을 비교해요.
            </p>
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

      <AnnoPair title="먼저 알아두기" sub={SITE.feature} list={[ROAD_TERMS, EC_TERMS]} next="직무분석도 알아두기" onNext={next} />
      <Anno a={JOB_TERMS} onNext={next} />

      <section className="g-panel" data-label="로그인하면?">
        <div className="g-inner how">
          <div className="g-how-text">
            <p className="g-ask reveal" style={{ '--d': '.08s' }}>로그인해야 쓸 수 있어요</p>
            <p className="g-sum reveal" style={{ '--d': '.16s' }}>{DIFF}</p>
            <button className="scroll-cue reveal" style={{ '--d': '.24s' }} onClick={next}>
              차근차근 따라해부기
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 4v15M6 13l6 6 6-6" />
              </svg>
            </button>
          </div>
          <img className="g-how-bugi reveal" style={{ '--d': '.2s' }} src="/bugi-map.png" alt="" />
        </div>
      </section>

      {STEPS.map((s, i) => (
        <section className="g-panel" key={s.t}>
          <div className={`g-inner step${s.key ? ' key' : ''}`}>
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
              {s.cta && go[CTA[s.cta].go] && (
                <button className="g-cta reveal" style={{ '--d': '.24s' }} onClick={go[CTA[s.cta].go]}>
                  {CTA[s.cta].label}
                </button>
              )}
              <button className="scroll-cue reveal" style={{ '--d': '.32s' }} onClick={next}>
                {i < STEPS.length - 1 ? (STEPS[i + 1].link ?? STEPS[i + 1].t) : '궁금한 점은 여기서 확인해부기'}
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 4v15M6 13l6 6 6-6" />
                </svg>
              </button>
            </div>
            {s.blank && (
              <div className="g-shots reveal from-right" style={{ '--d': '.2s' }}>
                {Array.from({ length: s.blank === true ? 1 : s.blank }, (_, k) => (
                  <figure className="scene" key={k}>
                    <div className="g-blank" style={{ '--r': s.ratio }}>사진 준비 중</div>
                  </figure>
                ))}
              </div>
            )}
            {(s.imgs || s.scenes) && (
              <div className={`g-shots reveal from-right${s.imgs?.[0].narrow ? ' narrow' : ''}`} style={{ '--d': '.2s' }}>
                {s.scenes && <SceneShot key={s.t} scenes={s.scenes} ratio={s.ratio} cap={s.cap} />}
                {s.imgs?.map((im, k) => (
                  <figure key={im.src}>
                    <div className="g-imgwrap">
                      <img src={im.src} alt={im.cap} loading="lazy" />
                      {k === 0 && s.tip?.dot && <Tap dot={s.tip.dot} />}
                    </div>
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
