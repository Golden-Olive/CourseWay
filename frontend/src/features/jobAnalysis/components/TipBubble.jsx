import { josa } from '../analysis.js'

// 길부기 한마디: 고르기 전에는 안내, 고른 뒤에는 가장 부족한 역량과 아직 없는 자격증을 알려 준다
export default function TipBubble({ company, comparison, certificates }) {
  let body
  if (!company) {
    body = (
      <>
        <b className="ja-tip-title">기업을 눌러 봐요!</b>
        <span>내 역량이 얼마나 맞는지 알려 줄게요.</span>
      </>
    )
  } else {
    const worst = comparison.biggestGap
    const todo = certificates.filter((c) => !c.owned).map((c) => c.name)
    body = (
      <>
        <span>
          {worst ? (
            <>
              <b>{worst.name}</b>
              {josa(worst.name, '이', '가')} 조금 부족해요! {company.advice}
            </>
          ) : (
            <>요구 역량을 모두 갖췄어요! 지금처럼 꾸준히 쌓아 가요.</>
          )}
        </span>
        {todo.length > 0 && (
          <span>
            자격증은 <b>{todo.join(', ')}</b>부터 도전해 봐요.
          </span>
        )}
      </>
    )
  }
  return (
    <div className="ja-tip">
      <img className="ja-tip-bugi" src="/bugi-guide.png" alt="" />
      <div className="ja-tip-bubble" aria-live="polite">
        {body}
      </div>
    </div>
  )
}
