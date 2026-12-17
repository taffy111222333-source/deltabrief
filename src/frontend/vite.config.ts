import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => ({
  // 静态只读版使用相对路径 './'，确保同一份 dist/ 可部署在任意域名或 GitHub Pages 子路径下
  base: mode === 'static' ? './' : '/',
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      // 本地开发时，所有 /api 请求自动转发给 FastAPI 后端
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
}))
