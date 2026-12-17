import { useState } from 'react'
import { SITE } from '../data/site.js'

const TERMS = [
  { k: SITE.feature, t: '내 목표 직업까지 이어지는 길', d: '가고 싶은 직업을 고르면 1학년 1학기부터 4학년 2학기까지, 학기마다 어떤 과목을 들으면 좋은지 길처럼 이어서 보여 주는 로드맵이에요.' },
  { k: '직무역량 · NCS', t: '직업이 요구하는 능력', d: 'NCS는 직업마다 해야 하는 일을 능력 단위로 나눈 국가직무능력표준이에요. 내가 고른 과목이 그 능력을 얼마나 채우는지 숫자로 보여 줘요.' },
  { k: '졸업학점', t: '졸업까지 채운 학점', d: '이미 이수한 학점과 내가 고른 과목의 학점을 더해서 졸업에 필요한 130학점 중 얼마나 왔는지 알려 줘요.' },
  { k: '추천 트랙', t: '직업에 어울리는 전공 트랙', d: '선택한 직업과 가장 잘 맞는 전공 트랙이에요. 맨 위에 파란색으로 나오는 트랙이 가장 추천하는 트랙이에요.' },
]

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
  t: '관심 있는 직군 찾기',
  d: '먼저 개발자, 엔지니어, 전기·전자, 데이터·AI, 보안, 기획·디자인 중에서 끌리는 분야를 골라요. 그다음 분야 안의 세부 직업을 보고 하고 싶은 직업을 골라요. 카드 속 설명을 읽어 보면 어떤 일을 하는 직업인지 알 수 있어요. 마음이 바뀌면 직업 바꾸기로 언제든 다시 고를 수 있어요.',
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
        chips: ['내 이름 · 학년/학기 표시', '골라 둔 직업과 과목 불러오기'],
        imgs: [{ src: '/guide/g-login.jpg', cap: '학번과 비밀번호로 로그인', narrow: true }],
      },
      PICK,
      {
        t: '남은 학기 로드맵 보기',
        d: '이미 들은 학기는 이수 완료로 표시되고 바꿀 수 없어요. 파란 핀이 지금 학기이고, 아래 길 위의 부기도 같은 곳에서 기다려요. 지금 학기부터 4학년 2학기까지 과목에 마우스를 올리면 파랗게 바뀌고, 누르면 고른 과목이 돼요.',
        imgs: [{ src: '/guide/g-roadmap.jpg', cap: '이수 완료 학기는 고정, 남은 학기만 고르기' }],
      },
      {
        t: '학기를 크게 보고 과목 고르기',
        d: '학기 카드를 누르면 그 학기를 크게 볼 수 있어요. 과목 설명과 관련 직무가 함께 나와서 이 과목이 내 직업에 어떻게 도움이 되는지 알 수 있어요. 위의 학기 버튼으로 다른 학기로 옮겨 가거나, 전체 학기 보기로 돌아올 수 있어요.',
        imgs: [{ src: '/guide/g-detail.jpg', cap: '과목을 고르면 오른쪽 숫자가 바로 바뀌어요' }],
      },
      RESULT,
    ],
  },
  guest: {
    label: '로그인 없이 쓰기',
    sum: '1-1부터 4-2까지 8학기를 처음부터 짜 봐요. 선택한 내용은 저장되지 않으니, 마지막에 이미지로 저장해 두세요.',
    steps: [
      { ...PICK, t: '상상로드 시작하고 직군 찾기', d: '첫 화면의 상상로드 시작하기를 누르고 “로그인 없이 사용하기”를 골라요. ' + PICK.d },
      {
        t: '8학기 전부 골라 보기',
        d: '이수 완료 학기가 없어서 1학년 1학기부터 4학년 2학기까지 모든 학기의 과목을 고를 수 있어요. 학기 카드를 누르면 크게 볼 수 있고, 과목을 고를 때마다 오른쪽 숫자가 바뀌어요.',
        imgs: [{ src: '/guide/g-guest.jpg', cap: '모든 학기에서 과목 고르기' }],
      },
      RESULT_GUEST,
      {
        t: '이미지로 저장하기',
        d: '화면 위쪽의 이미지로 저장 버튼을 누르면 내가 고른 과목과 졸업학점, 직무역량, 추천 트랙이 한 장에 담긴 이미지가 내려받아져요. 새로고침하거나 창을 닫으면 선택이 사라지니 마음에 드는 로드맵은 꼭 저장해 두세요.',
        chips: ['PNG 이미지 한 장', '새로고침하면 선택이 사라져요'],
        imgs: [{ src: '/guide/g-saved.jpg', cap: '저장되는 이미지 예시' }],
      },
    ],
  },
}

export default function GuidePage() {
  const [mode, setMode] = useState('login')
  const m = MODES[mode]
  return (
    <main className="guide">
      <section className="g-hero">
        <div>
          <h1>사용법</h1>
          <p>{SITE.name}가 처음이어도 괜찮아요. 순서대로 따라오면 나만의 상상로드가 완성돼요.</p>
        </div>
        <img src="/pose-s.png" alt="" />
      </section>

      <section className="g-block">
        <h2 className="g-title">
          <span>먼저 알아두기</span>
        </h2>
        <ul className="g-terms">
          {TERMS.map((x, i) => (
            <li key={x.k} style={{ '--i': i }}>
              <em>{x.k}</em>
              <b>{x.t}</b>
              <p>{x.d}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="g-block">
        <h2 className="g-title">
          <span>이렇게 써요</span>
        </h2>
        <div className="g-tabs" role="tablist">
          {Object.entries(MODES).map(([k, v]) => (
            <button key={k} role="tab" aria-selected={mode === k} className={mode === k ? 'on' : ''} onClick={() => setMode(k)}>
              {v.label}
            </button>
          ))}
        </div>
        <p className="g-sum">{m.sum}</p>
        <ol className="g-steps" key={mode}>
          {m.steps.map((s, i) => (
            <li key={s.t} className={s.imgs ? '' : 'noimg'}>
              <div className="g-text">
                <span className="num">{i + 1}</span>
                <h3>{s.t}</h3>
                <p>{s.d}</p>
                {s.chips && (
                  <ul className="g-chips">
                    {s.chips.map((c) => (
                      <li key={c}>{c}</li>
                    ))}
                  </ul>
                )}
              </div>
              {s.imgs && (
                <div className={`g-shots${s.imgs.length > 1 ? ' two' : ''}${s.imgs[0].narrow ? ' narrow' : ''}`}>
                  {s.imgs.map((im) => (
                    <figure key={im.src}>
                      <img src={im.src} alt={im.cap} loading="lazy" />
                      <figcaption>{im.cap}</figcaption>
                    </figure>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ol>
      </section>

      <section className="g-block">
        <h2 className="g-title">
          <span>자주 묻는 질문</span>
        </h2>
        <ul className="g-faq">
          {FAQ.map((f) => (
            <li key={f.q}>
              <b>{f.q}</b>
              <p>{f.a}</p>
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
