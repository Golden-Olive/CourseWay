import React from 'react'
import { createRoot } from 'react-dom/client'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
// 전역 → 기능 순서로 불러온다 (순서가 바뀌면 덮어쓰는 규칙이 달라진다)
import '../styles/tokens.css'
import '../styles/base.css'
import '../features/roadmap/roadmap.css'
import '../features/roadmap/startFlow.css'
import '../features/roadmap/changeSidebar.css'
import '../features/roadmap/extracurricular/extracurricular.css'
import '../features/career/career.css'
import '../features/search/search.css'
import '../features/jobAnalysis/jobAnalysis.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
