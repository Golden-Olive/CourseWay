// 학생별 로드맵 선택(직업, 듣고 싶은 과목)을 브라우저에 저장한다. 실제 서비스에서는 서버 저장으로 바꾼다.
const key = (studentId) => `courseway.plan.${studentId}`

export function loadPlan(studentId) {
  try {
    const saved = JSON.parse(localStorage.getItem(key(studentId)))
    // custom: 사용자가 과목을 직접 고른 적이 있는지. 없으면 화면에서 전체 선택으로 시작한다.
    // 예전 저장값(custom 없음)은 고른 과목이 있으면 직접 고른 것으로 본다.
    if (saved && Array.isArray(saved.selected)) return { ...saved, custom: saved.custom ?? saved.selected.length > 0 }
  } catch {
    // 저장값이 깨졌으면 처음부터 시작한다
  }
  return { jobId: null, selected: [], custom: false }
}

export function savePlan(studentId, plan) {
  localStorage.setItem(key(studentId), JSON.stringify(plan))
}
