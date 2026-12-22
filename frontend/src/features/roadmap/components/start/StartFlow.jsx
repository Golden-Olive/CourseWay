import { useEffect, useState } from 'react'
import ModalContainer from '../../../../shared/components/ModalContainer.jsx'
import { findJobIn, getFields, toFields } from '../../api.js'
import { getJobMatches, getTrackMatches } from '../../recommendApi.js'
import { shortTrack } from '../../trackList.js'
import JobPicker from '../JobPicker.jsx'
import EntryStep from './EntryStep.jsx'
import MatchStep from './MatchStep.jsx'
import TrackPicker from './TrackPicker.jsx'

// 상상로드 시작하기: 진입 → (직업 선택 → 추천 트랙 조합) 또는 (트랙 2개 선택 → 추천 직업 목록) → 로드맵
//   onDone({ jobId, tracks }): tracks는 고른 트랙 조합. 추천 없이 직업만 고르고 넘어가면 null
export default function StartFlow({ onDone, onClose }) {
  const [step, setStep] = useState('entry') // entry | job | jobTracks | track | trackJobs
  const [job, setJob] = useState(null) // { id, name }
  const [tracks, setTracks] = useState([])
  const [fields, setFields] = useState(null) // { list, failed }

  useEffect(() => {
    let alive = true
    getFields()
      .then((res) => alive && setFields({ list: toFields(res), failed: res.length === 0 }))
      .catch((e) => {
        console.info('[api] 분야 목록을 불러오지 못함:', e.message)
        if (alive) setFields({ list: [], failed: true })
      })
    return () => {
      alive = false
    }
  }, [])

  const screens = {
    entry: () => <EntryStep onJob={() => setStep('job')} onTrack={() => setStep('track')} />,
    job: () => (
      <JobPicker
        fields={fields?.list ?? null}
        failed={fields?.failed}
        currentJobId={null}
        onPick={(id) => {
          setJob(findJobIn(fields.list, id).job)
          setStep('jobTracks')
        }}
        onClose={onClose}
      />
    ),
    jobTracks: () => (
      <MatchStep
        key="jobTracks"
        target={job.name}
        title="추천 트랙 조합"
        desc="원하는 카드를 클릭하면 바로 선택됩니다. 좌우로 넘겨 조합을 비교해 보세요."
        load={() => getTrackMatches(job.name)}
        renderHead={(c) =>
          c.tracks.map((t, i) => (
            <span key={t} className="mc-track">
              <small>{i + 1}트랙</small>
              <b>{t}</b>
            </span>
          ))
        }
        onPick={(c) => onDone({ jobId: job.id, tracks: c.tracks })}
        back={{ label: '전공·트랙 선택하기', onClick: () => setStep('track') }}
        fallback={{ label: '이 직업으로 로드맵 보기 →', onClick: () => onDone({ jobId: job.id, tracks: null }) }}
      />
    ),
    track: () => (
      <TrackPicker
        initial={tracks}
        onNext={(picked) => {
          setTracks(picked)
          setStep('trackJobs')
        }}
        onClose={onClose}
      />
    ),
    trackJobs: () => (
      <MatchStep
        key="trackJobs"
        target={tracks.map(shortTrack).join(' · ')}
        title="추천 직업 목록"
        desc="원하는 직업을 클릭하면 로드맵으로 이동합니다. 좌우로 넘겨 비교해 보세요."
        load={() => getJobMatches(tracks)}
        renderHead={(c) => (
          <>
            <b className="mc-job">{c.job.name}</b>
            <span className="mc-sub">{c.job.summary}</span>
          </>
        )}
        onPick={(c) => onDone({ jobId: c.job.code, tracks })}
        back={{ label: '트랙 다시 선택하기', onClick: () => setStep('track') }}
        fallback={{ label: '희망 직업으로 시작하기 →', onClick: () => setStep('job') }}
      />
    ),
  }

  return <ModalContainer compact={step === 'entry'} onClose={onClose}>{screens[step]()}</ModalContainer>
}
