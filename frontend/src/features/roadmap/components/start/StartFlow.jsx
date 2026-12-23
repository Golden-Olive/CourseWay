import { useEffect, useState } from 'react'
import ModalContainer from '../../../../shared/components/ModalContainer.jsx'
import { findJobIn, getFields, getTracks, toFields } from '../../api.js'
import { getJobMatches, getTrackMatches } from '../../recommendApi.js'
import { shortTrack, toSet, toTrackGroups } from '../../trackList.js'
import JobPicker from '../JobPicker.jsx'
import BuildStep from './BuildStep.jsx'
import EntryStep from './EntryStep.jsx'
import MatchStep from './MatchStep.jsx'
import TrackPicker from './TrackPicker.jsx'

// 상상로드 시작하기: 진입 → (직업 선택 → 추천 트랙 조합) 또는 (트랙 2개 또는 학과 1개 선택 → 추천 직업 목록) → 로드맵
//   로드맵이 만들어질 때까지 모달에서 기다린 뒤 넘어간다.
//   onDone({ jobId, set, via, data }): set은 고른 트랙 세트 값(예: 'V021,V022'), data는 받아 둔 서버 응답 { road, jobSets }
//   via: 어느 길로 골랐는지 'job'(직업 → 트랙 조합) 또는 'track'(트랙 → 직업). 상상로드의 '로드맵 변경'이 첫 탭을 고를 때 쓴다
//   onClose: 바깥 클릭·Esc로 닫을 때 부른다. 없으면 고르기 전에는 닫히지 않는다
const FADE_MS = 220 // 단계 전환 시간 (startFlow.css .flow-step과 같은 값)

export default function StartFlow({ onDone, onClose }) {
  const [step, setStep] = useState('entry') // entry | job | jobTracks | track | trackJobs | build
  const [moved, setMoved] = useState(false) // 첫 화면에서 한 번이라도 넘어갔는가
  const [leaving, setLeaving] = useState(null) // 사라지는 중인 이전 화면 { step, view }
  const [job, setJob] = useState(null) // { id, name }
  const [tracks, setTracks] = useState([]) // 고른 트랙·학과 [{ code, name, isDept }]
  const [fields, setFields] = useState(null) // { list, failed }
  const [choice, setChoice] = useState(null) // 카드에서 고른 { jobId, jobName, set, from: 고른 화면 }
  const [groups, setGroups] = useState(null) // 트랙 선택 화면의 { list, failed }

  useEffect(() => {
    let alive = true
    getFields()
      .then((res) => alive && setFields({ list: toFields(res), failed: res.length === 0 }))
      .catch((e) => {
        console.info('[api] 분야 목록을 불러오지 못함:', e.message)
        if (alive) setFields({ list: [], failed: true })
      })
    getTracks()
      .then((res) => alive && setGroups({ list: toTrackGroups(res), failed: false }))
      .catch((e) => {
        console.info('[api] 트랙 목록을 불러오지 못함:', e.message)
        if (alive) setGroups({ list: [], failed: true })
      })
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    if (!leaving) return
    const t = setTimeout(() => setLeaving(null), FADE_MS)
    return () => clearTimeout(t)
  }, [leaving])

  // 다음 화면으로. 프레임은 그대로 두고 이전 화면과 겹쳐 바꾼다(크기가 다른 첫 화면은 프레임째 새로 뜬다)
  const go = (next) => {
    setMoved(true)
    setLeaving(step === 'entry' || next === 'entry' ? null : { step, view: screens[step]() })
    setStep(next)
  }
  const build = (picked) => {
    setChoice({ ...picked, from: step })
    go('build')
  }

  const screens = {
    entry: () => <EntryStep onJob={() => go('job')} onTrack={() => go('track')} />,
    job: () => (
      <JobPicker
        fields={fields?.list ?? null}
        failed={fields?.failed}
        currentJobId={job?.id ?? null}
        onPick={(id) => {
          setJob(findJobIn(fields.list, id).job)
          go('jobTracks')
        }}
        onBack={() => go('entry')}
      />
    ),
    jobTracks: () => (
      <MatchStep
        key="jobTracks"
        target={job.name}
        title="추천 트랙 조합"
        desc="원하는 카드를 클릭하면 바로 선택됩니다. 좌우로 넘겨 조합을 비교해 보세요."
        load={(watch) => getTrackMatches(job.name, watch)}
        renderHead={(c) =>
          c.tracks.map((t, i) => (
            <span key={t.code} className="mc-track">
              <small>{c.kind === '학과' ? '학과' : `${i + 1}트랙`}</small>
              <b>{t.name}</b>
            </span>
          ))
        }
        onPick={(c) => build({ jobId: job.id, jobName: job.name, set: c.id })}
        back={{ label: '직업 다시 선택하기', onClick: () => go('job') }}
        fallback={{ label: '전공·트랙으로 시작하기 →', onClick: () => go('track') }}
      />
    ),
    track: () => (
      <TrackPicker
        groups={groups?.list ?? null}
        failed={groups?.failed}
        initial={tracks}
        onNext={(picked) => {
          setTracks(picked)
          go('trackJobs')
        }}
        onBack={() => go('entry')}
      />
    ),
    trackJobs: () => (
      <MatchStep
        key="trackJobs"
        target={tracks.map((t) => shortTrack(t.name)).join(' · ')}
        title="추천 직업 목록"
        desc="원하는 직업을 클릭하면 로드맵으로 이동합니다. 좌우로 넘겨 비교해 보세요."
        load={() => getJobMatches(toSet(tracks))}
        renderHead={(c) => (
          <>
            <b className="mc-job">{c.name}</b>
            <span className="mc-sub">{findJobIn(fields?.list, c.id)?.field.name}</span>
          </>
        )}
        onPick={(c) => build({ jobId: c.id, jobName: c.name, set: toSet(tracks) })}
        back={{ label: '트랙 다시 선택하기', onClick: () => go('track') }}
        fallback={{ label: '희망 직업으로 시작하기 →', onClick: () => go('job') }}
      />
    ),
    build: () => <BuildStep job={choice.jobName} set={choice.set} onReady={(data) => onDone({ jobId: choice.jobId, set: choice.set, via: choice.from === 'jobTracks' ? 'job' : 'track', data })} onBack={() => go(choice.from)} />,
  }

  return (
    <ModalContainer compact={step === 'entry'} late={!moved} onClose={onClose}>
      {leaving && leaving.step !== step && (
        <div key={leaving.step} className="flow-step out" aria-hidden="true" inert="">
          {leaving.view}
        </div>
      )}
      <div key={step} className={leaving ? 'flow-step in' : 'flow-step'}>
        {screens[step]()}
      </div>
    </ModalContainer>
  )
}
