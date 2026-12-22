import { useEffect, useState } from 'react'
import { ANALYSIS_FAILED, getJobSets, getRoadmap } from '../../api.js'
import BackButton from './BackButton.jsx'
import Loading from './Loading.jsx'

// 고른 직업·트랙 세트의 로드맵이 만들어질 때까지 기다리는 화면
//   onReady({ road, jobSets }): 로드맵이 준비되면 부른다, onBack: 추천 목록으로 돌아가기
export default function BuildStep({ job, set, onReady, onBack }) {
  const [attempt, setAttempt] = useState(0) // '다시 시도'를 누른 횟수
  const [analyzing, setAnalyzing] = useState(false)
  const [error, setError] = useState(null)
  useEffect(() => {
    let alive = true
    const load = async () => {
      const jobSets = await getJobSets(job, { onAnalyzing: () => setAnalyzing(true), isAlive: () => alive })
      if (!alive) return
      setAnalyzing(false)
      const road = await getRoadmap(job, set)
      if (alive) onReady({ road, jobSets })
    }
    load().catch((e) => {
      console.info('[api] 로드맵을 만들지 못함:', e.message)
      if (alive) setError(e)
    })
    return () => {
      alive = false
    }
  }, [attempt]) // eslint-disable-line react-hooks/exhaustive-deps

  const retry = () => {
    setError(null)
    setAnalyzing(false)
    setAttempt((n) => n + 1)
  }

  return (
    <div className="match">
      <div className="match-top">
        <h2 id="modal-title">
          <em>{job}</em> 로드맵
        </h2>
        <BackButton label="추천 목록으로 돌아가기" onClick={onBack} />
      </div>
      <div className="match-empty">
        {error ? (
          <>
            <p role="alert">{error.status === ANALYSIS_FAILED ? '이 직업을 분석하지 못했어요.' : '로드맵을 만들지 못했어요.'}</p>
            <button type="button" className="jp-go" onClick={retry}>
              다시 시도하기
            </button>
          </>
        ) : (
          <Loading text="로드맵 생성 중..." scene="roadmap" />
        )}
      </div>
    </div>
  )
}
