// 학생별 로드맵 선택(직업, 듣고 싶은 과목)을 브라우저에 저장한다. 실제 서비스에서는 서버 저장으로 바꾼다.
const key = (studentId) => `courseway.plan.${studentId}`

export function loadPlan(studentId) {
  try {
    const saved = JSON.parse(localStorage.getItem(key(studentId)))
    if (saved && Array.isArray(saved.selected)) return saved
  } catch {
    // 저장값이 깨졌으면 처음부터 시작한다
  }
  return { jobId: null, selected: [] }
}

export function savePlan(studentId, plan) {
  localStorage.setItem(key(studentId), JSON.stringify(plan))
}
