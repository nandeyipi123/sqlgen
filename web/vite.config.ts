import { fileURLToPath, URL } from 'node:url'

import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

// 后端地址：默认本机 8080；联调临时 mock 后端时可用环境变量覆盖，例如
//   $env:SQLGEN_API_TARGET='http://127.0.0.1:18080'; npm run dev
const apiTarget = process.env.SQLGEN_API_TARGET ?? 'http://127.0.0.1:8080'

// Vite 配置：开发端口 5173，/api 反向代理到后端 8080
// 构建 base 由 VITE_APP_BASE 控制：默认 '/'（本地/根路径部署）；
// 子路径部署用 `npm run build:subpath`（读取 .env.subpath 的 /sqlgen/），不影响 dev。
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  return {
    base: env.VITE_APP_BASE || '/',
    plugins: [vue()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      host: '127.0.0.1',
      port: 5173,
      // 端口被占用时直接报错，避免静默换端口后与文档 / 联调地址不一致
      strictPort: true,
      proxy: {
        '/api': {
          target: apiTarget,
          changeOrigin: true,
          // SSE 是长连接，不设置代理层超时；超时策略由前端 SSE 客户端自己控制
          timeout: 0,
          proxyTimeout: 0,
        },
      },
    },
  }
})
