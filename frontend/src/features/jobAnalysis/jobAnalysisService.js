// 직무분석 데이터 불러오기
// - API가 켜져 있으면 서버에서 받고, 실패하면 예시 데이터(mocks/jobAnalysis.json)로 보여 준다
// - 항상 화면 모델을 돌려주고 예외를 던지지 않는다
import sample from '../../mocks/jobAnalysis.json'
import { toAnalysisModel } from './jobAnalysisAdapter.js'
import { getJobAnalysis, isJobAnalysisApiEnabled } from './jobAnalysisApi.js'

export async function loadJobAnalysis(user) {
  if (isJobAnalysisApiEnabled()) {
    try {
      return { model: toAnalysisModel(await getJobAnalysis(user?.studentId)), source: 'server' }
    } catch (e) {
      console.warn('[직무분석] 서버 호출 실패, 예시 데이터로 보여 줍니다:', e.message)
    }
  }
  return { model: toAnalysisModel(sample), source: 'sample' }
}
