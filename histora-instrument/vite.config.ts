import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  // 客户端默认走同源相对路径（见 src/api/client.ts 的 BASE），所以 dev server
  // 必须把这四个前缀转给后端；否则页面从 5173 打开、请求打到 8765 就是跨源，
  // 会被 CORS 拦成"未接入"，而 UI 会诚实地把拦到的东西画成错误态。
  server: {
    proxy: ['/api', '/model-control', '/models', '/health'].reduce(
      (acc, prefix) => {
        acc[prefix] = { target: 'http://127.0.0.1:8765', changeOrigin: true }
        return acc
      },
      {} as Record<string, { target: string; changeOrigin: boolean }>,
    ),
  },
})
