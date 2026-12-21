import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // /api 로 시작하는 요청은 FastAPI(127.0.0.1:8000)로 넘긴다.
  // 백엔드 라우터는 /fields, /roadmap 처럼 /api 없이 열려 있으므로 넘길 때 /api 를 떼어 낸다.
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', rewrite: (p) => p.replace(/^\/api/, '') } } },
})
