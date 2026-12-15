/**
 * 路由与全局守卫
 *
 * - /login、/admin/login 公开
 * - /admin/** 需要 adminToken（未验证 → 管理员登录页，登录后回到原地址）
 * - 其余页面需要 userToken（未登录 → /login?redirect=原地址）
 * - 开发环境额外注册 /dev/sse 自测页（生产构建不包含）
 */

import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import { useAuthStore } from '@/stores/auth'
import { getAdminExpireAt, getAdminToken, getUserToken } from '@/utils/auth-storage'
import { parseBackendDateTime } from '@/utils/format'

/** 管理员 token 是否有效（以 localStorage 为准，避免 Pinia 旧状态造成登录页弹回循环） */
function hasValidAdminToken(): boolean {
  if (getAdminToken() === '') return false
  const timestamp = parseBackendDateTime(getAdminExpireAt())
  return timestamp === null || timestamp > Date.now()
}

declare module 'vue-router' {
  interface RouteMeta {
    /** 无需登录即可访问 */
    public?: boolean
    /** 需要管理员 token */
    requiresAdmin?: boolean
    /** 浏览器标题（不含系统名后缀） */
    title?: string
  }
}

/** 只允许站内相对路径，防止 redirect 参数被拿来做开放跳转 */
function safeRedirect(value: unknown): string | null {
  if (typeof value !== 'string') return null
  if (!value.startsWith('/') || value.startsWith('//')) return null
  if (value.startsWith('/login') || value.startsWith('/admin/login')) return null
  return value
}

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/',
    component: () => import('@/layouts/FrontLayout.vue'),
    children: [
      { path: '', redirect: '/chat' },
      {
        path: 'chat',
        name: 'chat',
        component: () => import('@/views/ChatView.vue'),
        meta: { title: '智能问答' },
      },
      {
        path: 'history',
        name: 'history',
        component: () => import('@/views/HistoryView.vue'),
        meta: { title: '历史会话' },
      },
      {
        path: 'dict',
        name: 'dict',
        component: () => import('@/views/DictView.vue'),
        meta: { title: '字段速查' },
      },
      {
        path: 'dict/enums',
        name: 'dict-enums',
        component: () => import('@/views/DictEnumsView.vue'),
        meta: { title: '枚举速查' },
      },
      {
        path: 'dict/orgs',
        name: 'dict-orgs',
        component: () => import('@/views/DictOrgsView.vue'),
        meta: { title: '组织速查' },
      },
    ],
  },
  {
    path: '/admin/login',
    name: 'admin-login',
    component: () => import('@/views/admin/AdminLoginView.vue'),
    meta: { public: true, title: '管理员登录' },
  },
  {
    path: '/admin',
    component: () => import('@/layouts/AdminLayout.vue'),
    meta: { requiresAdmin: true },
    children: [
      {
        path: '',
        name: 'admin-dashboard',
        component: () => import('@/views/admin/AdminDashboardView.vue'),
        meta: { title: '管理概览', requiresAdmin: true },
      },
      {
        path: 'dict',
        name: 'admin-dict',
        component: () => import('@/views/admin/AdminDictView.vue'),
        meta: { title: '字段字典审核', requiresAdmin: true },
      },
      {
        path: 'table-pool',
        name: 'admin-table-pool',
        component: () => import('@/views/admin/AdminTablePoolView.vue'),
        meta: { title: '表池管理', requiresAdmin: true },
      },
      {
        path: 'orgs',
        name: 'admin-orgs',
        component: () => import('@/views/admin/AdminOrgsView.vue'),
        meta: { title: '组织字典', requiresAdmin: true },
      },
      {
        path: 'datasource',
        name: 'admin-datasource',
        component: () => import('@/views/admin/AdminDatasourceView.vue'),
        meta: { title: '数据源', requiresAdmin: true },
      },
      {
        path: 'config',
        name: 'admin-config',
        component: () => import('@/views/admin/AdminConfigView.vue'),
        meta: { title: '系统配置', requiresAdmin: true },
      },
      {
        path: 'enums',
        name: 'admin-enums',
        component: () => import('@/views/admin/AdminEnumsView.vue'),
        meta: { title: '枚举值管理', requiresAdmin: true },
      },
      {
        path: 'glossary',
        name: 'admin-glossary',
        component: () => import('@/views/admin/AdminGlossaryView.vue'),
        meta: { title: '业务口径字典', requiresAdmin: true },
      },
      {
        path: 'examples',
        name: 'admin-examples',
        component: () => import('@/views/admin/AdminExamplesView.vue'),
        meta: { title: '范例库', requiresAdmin: true },
      },
      {
        path: 'stats',
        name: 'admin-stats',
        component: () => import('@/views/admin/AdminPlaceholderView.vue'),
        props: {
          title: '用量与成本统计',
          description: '今日调用量、token 消耗、估算费用、准确率趋势与评测报告。',
          milestone: 'M4',
        },
        meta: { title: '用量与成本统计', requiresAdmin: true },
      },
      {
        path: 'chat-log',
        name: 'admin-chat-log',
        component: () => import('@/views/admin/AdminChatLogView.vue'),
        meta: { title: '问答日志', requiresAdmin: true },
      },
    ],
  },
  // 开发自测页：仅在 npm run dev 时注册，生产构建不包含
  ...(import.meta.env.DEV
    ? [
        {
          path: '/dev/sse',
          name: 'dev-sse',
          component: () => import('@/views/dev/SseTestView.vue'),
          meta: { public: true, title: 'SSE 客户端自测（开发）' },
        } satisfies RouteRecordRaw,
      ]
    : []),
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { public: true, title: '页面不存在' },
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach((to) => {
  const auth = useAuthStore()

  // 管理员登录页：以 storage token + 过期时间为准（不能只看 store，避免 401 后弹回）
  if (to.name === 'admin-login') {
    return hasValidAdminToken() ? { path: '/admin' } : true
  }

  // 管理端全部页面需要管理员 token（以 storage 为准）
  if (to.path.startsWith('/admin')) {
    if (!hasValidAdminToken()) {
      if (auth.adminToken !== '' || auth.isAdmin) auth.adminLogout()
      return { path: '/admin/login', query: { redirect: to.fullPath } }
    }
    return true
  }

  // 公开页
  if (to.meta.public) {
    if (to.name === 'login' && getUserToken() !== '') {
      return safeRedirect(to.query.redirect) ?? '/chat'
    }
    return true
  }

  // 其余页面需要普通用户登录（以 storage 为准）
  if (getUserToken() === '') {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  return true
})

router.afterEach((to) => {
  const title = to.meta.title
  document.title = title !== undefined ? `${title} · SQLGen 智能取数` : 'SQLGen · 智能取数'
})

export default router
