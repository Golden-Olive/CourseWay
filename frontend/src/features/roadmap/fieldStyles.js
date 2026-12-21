// 직업 분야 색. 서버(GET /fields)는 색을 주지 않으므로 분야마다 이 팔레트를 순서대로 나눠 쓴다.
//   id는 FieldIcon 그림 이름. SLUG_STYLE(api.js)에 있는 분야(NCS 대분류 코드)는 정해진 색을 쓴다.
export const FIELD_STYLES = [
  { id: 'dev', color: '#bcc8f0', ink: '#1d2f7a', accent: '#0f5be8', deep: '#0a3a99', glow: '#6fe0f5' },
  { id: 'eng', color: '#b9f0d9', ink: '#0f5a3f', accent: '#0e9f6e', deep: '#0b5e46', glow: '#86f0c9' },
  { id: 'elec', color: '#f5d5bb', ink: '#7a3d0f', accent: '#e8741a', deep: '#9a4a0c', glow: '#ffc98f' },
  { id: 'data', color: '#d9bff0', ink: '#4b1f7a', accent: '#8a4fe0', deep: '#4e2a96', glow: '#d6bcff' },
  { id: 'sec', color: '#f0b9c8', ink: '#7a1f3a', accent: '#e0436f', deep: '#8f1f44', glow: '#ffb6ca' },
  { id: 'design', color: '#b9e6f0', ink: '#0f4f66', accent: '#0aa5c9', deep: '#0a6580', glow: '#9bf0ff' },
]
