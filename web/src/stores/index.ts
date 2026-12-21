import { createPinia } from 'pinia'

/** 全局唯一 Pinia 实例（main.ts 安装，路由守卫里可直接 useAuthStore） */
export const pinia = createPinia()
