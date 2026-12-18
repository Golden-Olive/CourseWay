import { useEffect, useState } from 'react'
import { SITE } from '../shared/config/site.js'

// 실제 화면(오른쪽 패널)의 어느 줄을 가리키는지: y는 이미지 높이 기준, x는 이미지 너비 기준 위치
const TERMS = [
  { y: 0.028, x: 0.74, q: `${SITE.feature}란?`, d: '가고 싶은 직업을 고르면 학기마다 들으면 좋을 과목을 길처럼 이어서 보여 주는 나만의 로드맵이에요.' },
  { y: 0.2, x: 0.33, q: '추천 트랙이란?', d: '직업과 가장 잘 맞는 전공 트랙이에요. 맨 위 파란색이 가장 추천하는 트랙이고, 로그인하면 내 트랙도 바로 밑에 보여요.' },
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
  { q: '로그인 없이도 쓸 수 있나요?', a: '네, 상상로드 시작하기를 누르고 “로그인 없이 사용하기”를 고르면 바로 쓸 수 있어요. 대신 선택한 내용이 저장되지 않으니 마지막에 이미지로 저장해 두세요.' },
  { q: '로그인하면 무엇이 달라지나요?', a: '내 수강 기록이 반영돼요. 이미 들은 학기는 이수 완료로 표시되고, 남은 학기만 골라요. 고른 직업과 과목은 자동으로 저장돼서 다시 들어와도 그대로예요.' },
  { q: '직업을 바꾸면 고른 과목은 어떻게 되나요?', a: '고른 과목은 그대로 남아요. 직업만 바뀌고 졸업학점과 직무역량이 새 직업 기준으로 다시 계산돼요.' },
  { q: '지난 학기 과목도 고를 수 있나요?', a: '로그인했을 때 이미 들은 학기는 이수 완료로 표시되고 고를 수 없어요. 로그인 없이 쓰면 1-1부터 4-2까지 모두 고를 수 있어요.' },
  { q: '이미지는 어떻게 저장하나요?', a: '로그인 없이 쓸 때 화면 위쪽의 이미지로 저장 버튼을 누르면 학기별 과목과 졸업학점, 직무역량이 담긴 PNG 이미지가 내려받아져요.' },
  { q: '결과는 어디서 다시 볼 수 있나요?', a: `로그인했다면 헤더의 ${SITE.feature} 메뉴에서 언제든 볼 수 있어요. 로그인 없이 만든 결과는 저장되지 않으니 이미지로 저장해 두세요.` },
  { q: '과목은 몇 개까지 고를 수 있나요?', a: '개수 제한은 없어요. 졸업학점 숫자가 올라가는 걸 보면서 원하는 만큼 골라 보세요. 다시 누르면 선택이 풀려요.' },
  { q: '부기는 무슨 일을 하나요?', a: '아래 길 위의 부기가 지금 내가 있는 학기를 알려 줘요. 로그인하지 않았을 땐 출발선에서 시작하고, 학기를 누르면 부기가 그 학기까지 걸어가요.' },
]

const PICK = {
  n: 0,
  t: '관심 있는 직업 카테고리 찾기',
  d: '먼저 끌리는 분야를 골라요. 그다음 분야 안의 세부 직업을 보고 하고 싶은 직업을 골라요. 카드 속 설명을 읽어 보면 어떤 일을 하는 직업인지 알 수 있어요. 마음이 바뀌면 직업 바꾸기로 언제든 다시 고를 수 있어요.',
  imgs: [
    { src: '/guide/g-field.jpg', cap: '① 분야 고르기' },
    { src: '/guide/g-job.jpg', cap: '② 세부 직업 고르기' },
  ],
}

const RESULT = {
  n: 0,
  t: '결과 확인하기',
  d: '오른쪽 패널에 결과가 모여 있어요. 졸업학점은 130학점 중 몇 학점을 채웠는지, 직무역량은 선택한 직업의 능력 단위를 몇 개나 채웠는지 보여 줘요. 능력 단위마다 채운 개수가 따로 나와서 어떤 능력이 부족한지도 알 수 있어요. 부족한 능력은 관련 직무가 있는 과목으로 채워 보세요.',
  imgs: [{ src: '/guide/g-panel.jpg', cap: '졸업학점과 직무역량 한눈에', narrow: true }],
}

const RESULT_GUEST = { ...RESULT, imgs: [{ src: '/guide/g-panel-guest.jpg', cap: '졸업학점과 직무역량 한눈에', narrow: true }] }

const MODES = {
  login: {
    label: '로그인하고 쓰기',
    sum: '내 수강 기록이 반영돼요. 이미 들은 학기는 이수 완료로 고정되고, 남은 학기의 로드맵만 짜요. 선택은 자동으로 저장돼요.',
    steps: [
      {
        t: '로그인하기',
        d: '오른쪽 위의 로그인 버튼을 누르고 학번과 비밀번호를 입력해요. 로그인하면 내 이름과 학년·학기가 나오고, 헤더의 ' + SITE.feature + ' 메뉴로 로드맵을 열 수 있어요.',
        imgs: [{ src: '/guide/g-login.jpg', cap: '학번과 비밀번호로 로그인', narrow: true }],
      },
      PICK,
      {
        t: '남은 학기 로드맵 보기',
        d: '이미 들은 학기는 이수 완료로 표시되고 바꿀 수 없어요. 파란 핀이 지금 학기이고, 아래 길 위의 부기도 같은 곳에서 출발해요. 지금 학기부터 4학년 2학기까지 과목에 마우스를 올리면 파랗게 바뀌고, 누르면 고른 과목이 돼요.',
        imgs: [{ src: '/guide/g-roadmap.jpg', cap: '이수 완료 학기는 고정, 남은 학기만 고르기' }],
      },
      {
        t: '학기를 크게 보고 과목 고르기',
        d: '학기 카드를 누르면 그 학기를 크게 볼 수 있어요. 과목마다 나오는 관련 직무에 마우스를 올리면 직무 상세보기가 떠요. 그 직무가 어떤 일인지, 이 로드맵에서 관련 과목이 몇 개인지 알려 줘서 이 과목을 왜 들어야 하는지 바로 알 수 있어요. 학기를 옮길 때마다 아래 길 위의 부기도 그 학기까지 함께 걸어가요.',
        imgs: [{ src: '/guide/g-detail.jpg', cap: '관련 직무에 마우스를 올리면 직무 상세보기' }],
      },
      RESULT,
      {
        t: '이미지로 저장하기',
        d: '화면 위쪽의 이미지로 저장 버튼을 누르면 내가 고른 과목과 졸업학점, 직무역량, 추천 트랙, 내 트랙이 한 장에 담긴 이미지가 내려받아져요. 선택은 자동으로 저장되지만, 이미지로 받아 두면 상담이나 친구와 이야기할 때 바로 보여 줄 수 있어요.',
        imgs: [{ src: '/guide/g-saved.jpg', cap: '저장되는 이미지 예시' }],
      },
    ],
  },
  guest: {
    label: '로그인 없이 쓰기',
    sum: '1-1부터 4-2까지 8학기를 처음부터 짜 봐요. 선택한 내용은 저장되지 않으니, 마지막에 이미지로 저장해 두세요.',
    steps: [
      { ...PICK, t: '상상로드 시작하고 직업 카테고리 찾기', d: '첫 화면의 상상로드 시작하기를 누르고 “로그인 없이 사용하기”를 골라요. ' + PICK.d },
      {
        t: '8학기 전부 골라 보기',
        d: '이수 완료 학기가 없어서 1학년 1학기부터 4학년 2학기까지 모든 학기의 과목을 고를 수 있어요. 학기 카드를 누르면 크게 볼 수 있고, 관련 직무에 마우스를 올리면 직무 상세보기가 떠요. 과목을 고를 때마다 오른쪽 숫자도 바뀌고, 아래 길 위의 부기는 출발선에서 시작해 내가 보는 학기까지 함께 걸어가요.',
        imgs: [{ src: '/guide/g-guest.jpg', cap: '모든 학기에서 과목 고르기' }],
      },
      RESULT_GUEST,
      {
        t: '이미지로 저장하기',
        d: '화면 위쪽의 이미지로 저장 버튼을 누르면 내가 고른 과목과 졸업학점, 직무역량, 추천 트랙이 한 장에 담긴 이미지가 내려받아져요. 새로고침하거나 창을 닫으면 선택이 사라지니 마음에 드는 로드맵은 꼭 저장해 두세요.',
        imgs: [{ src: '/guide/g-saved-guest.jpg', cap: '저장되는 이미지 예시' }],
      },
    ],
  },
}

const next = (e) => e.currentTarget.closest('.g-panel')?.nextElementSibling?.scrollIntoView({ behavior: 'smooth' })

export default function GuidePage() {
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
              입학부터 졸업까지, 진로 로드맵을 알려주는 길잡이
            </p>
            <ul className="body points reveal" style={{ '--d': '.24s' }}>
              <li><b>{SITE.feature}:</b> 희망 직업까지 들을 과목을 학기별 길로 보여 줘요.</li>
              <li><b>직무 역량 분석:</b> 고른 과목이 직무 역량을 얼마나 채우는지 알려 줘요.</li>
              <li><b>검색:</b> 궁금한 걸 자유롭게 물으면 바로 답해 줘요.</li>
            </ul>
            <button
              className="scroll-cue reveal"
              style={{ '--d': '.32s' }}
              onClick={next}
            >
              사용법 확인해부기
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
              <button className="scroll-cue reveal" style={{ '--d': '.24s' }} onClick={next}>
                {i < m.steps.length - 1 ? `다음은 ${m.steps[i + 1].t}` : '궁금한 점은 여기서 확인해부기'}
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 4v15M6 13l6 6 6-6" />
                </svg>
              </button>
            </div>
            {s.imgs && (
              <div className={`g-shots reveal from-right${s.imgs[0].narrow ? ' narrow' : ''}`} style={{ '--d': '.2s' }}>
                {s.imgs.map((im) => (
                  <figure key={im.src}>
                    <img src={im.src} alt={im.cap} loading="lazy" />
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
