import { useCallback, useEffect, useRef, useState } from 'react'
import { getFields, getJobSets, getRoadmap, getTracks, getTrackJobs, toFields } from '../roadmap/api.js'
import { getExtracurricular } from '../roadmap/extracurricular/extracurricularApi.js'
import { getMyRoadmaps, toItems } from './myRoadmaps.js'
import { toTrackGroups } from '../roadmap/trackList.js'

// 화면에 필요한 서버 자료를 이름으로 받아 두고 다시 쓴다.
//   'fields' 분야·직업, 'tracks' 학부별 트랙, 'sets:직업이름' 추천 트랙 조합, 'jobs:세트' 추천 직업, 'road:세트:직업이름' 로드맵,
//   'extra:직업이름' 이수한 비교과와 추천 비교과, 'mine' 로그인한 학생이 연 로드맵 목록
// 돌려주는 값: { res: { [이름]: { status, data, error, analyzing } }, load(이름) }. 실패한 자료는 load를 다시 부르면 다시 받는다
export default function useResources() {
  const [res, setRes] = useState({})
  const requests = useRef(new Map())
  const alive = useRef(false)
  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
    }
  }, [])

  const load = useCallback((name) => {
    const put = (patch) => alive.current && setRes((r) => ({ ...r, [name]: { ...r[name], ...patch } }))
    if (!requests.current.has(name)) {
      put({ status: 'loading', error: null, analyzing: false })
      const watch = { onAnalyzing: () => put({ analyzing: true }), isAlive: () => alive.current }
      const request = fetchers[name.split(':')[0]](name.slice(name.indexOf(':') + 1), watch, load)
      requests.current.set(name, request)
      request
        .then((data) => (data ? put({ status: 'ready', data, analyzing: false }) : requests.current.delete(name))) // 화면이 닫혀 확인을 멈췄으면 null이 온다
        .catch((error) => {
          console.info(`[api] ${name} 불러오지 못함:`, error.message)
          requests.current.delete(name)
          put({ status: 'failed', error, analyzing: false })
        })
    }
    return requests.current.get(name)
  }, [])
  return { res, load }
}

const fetchers = {
  fields: async () => toFields(await getFields()),
  tracks: async () => toTrackGroups(await getTracks()),
  sets: (job, watch) => getJobSets(job, watch),
  jobs: async (set) => (await getTrackJobs(set)).jobs,
  extra: (job) => getExtracurricular({ name: job }),
  mine: async (_key, _watch, load) => toItems(...(await Promise.all([getMyRoadmaps(), load('fields'), load('tracks')]))),
  road: async (key, _watch, load) => {
    const at = key.indexOf(':')
    const [set, job] = [key.slice(0, at), key.slice(at + 1)]
    const jobSets = await load(`sets:${job}`) // 분석 전 직업이면 끝날 때까지 기다린다
    return jobSets && { jobSets, road: await getRoadmap(job, set) }
  },
}
