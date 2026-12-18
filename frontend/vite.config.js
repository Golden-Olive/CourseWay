import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // /api 로 시작하는 요청은 FastAPI(127.0.0.1:8000)로 넘긴다
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
