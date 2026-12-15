/**
 * axios 实例与统一拦截
 *
 * - baseURL `${import.meta.env.BASE_URL}api`（dev 下为 /api，由 Vite 代理到 127.0.0.1:8080；子路径构建为 /sqlgen/api）
 * - 请求拦截：按 authScope 自动加 Authorization: Bearer <token>
 * - 响应拦截：统一解包 {code,msg,data}；code !== 0 抛 ApiError 并提示 msg；
 *   401 清 token 跳登录（管理员走管理员登录页）
 * - 网络层错误给出中文兜底文案（后端没起时也能看懂）
 */

import axios, { AxiosError, type AxiosRequestConfig, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'

import { clearToken, getAdminToken, getUserToken } from '@/utils/auth-storage'
import type { ApiEnvelope } from './types'

/** 鉴权范围 */
export type AuthMode = 'user' | 'admin' | 'none'

/** 项目内统一请求配置 */
export interface ApiRequestConfig extends AxiosRequestConfig {
  /** 使用哪个 token：默认按 URL 判断（/admin 开头用 adminToken，其余 userToken） */
  authScope?: AuthMode
  /** 为 true 时不弹全局错误提示（例如登录页在表单内联展示） */
  silent?: boolean
}

/** axios 内部配置上的自定义字段（拦截器里读取用） */
type InternalConfig = InternalAxiosRequestConfig & {
  authScope?: AuthMode
  silent?: boolean
}

/** 业务错误：带后端 code，便于调用方区分 401 / 429 等 */
export class ApiError extends Error {
  /** 业务码（docs/04 §1.1） */
  readonly code: number
  /** HTTP 状态码（网络错误为 0） */
  readonly httpStatus: number

  constructor(message: string, code: number, httpStatus: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.httpStatus = httpStatus
  }
}

/** 判断某个请求使用哪个 token */
function resolveAuthScope(config: ApiRequestConfig | InternalConfig | undefined): AuthMode {
  if (config?.authScope !== undefined) return config.authScope
  const url = config?.url ?? ''
  return url.startsWith('/admin') ? 'admin' : 'user'
}

/** 网络层 / HTTP 层错误转中文文案 */
function friendlyErrorMessage(error: AxiosError<ApiEnvelope<unknown>>): string {
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
    return '请求超时，请稍后重试'
  }
  if (error.response === undefined) {
    // fetch / axios 层都没有拿到响应：后端没起、代理不通、网络断开
    return '无法连接服务，请确认后端已启动（http://127.0.0.1:8080）'
  }
  const status = error.response.status
  // Vite 代理在后端未启动时返回 502/503/504（空响应体），按「连不上后端」处理
  if (status === 502 || status === 503 || status === 504) {
    return '无法连接服务，请确认后端已启动（http://127.0.0.1:8080）'
  }
  if (status === 403) return '无管理员权限'
  if (status === 404) return '接口不存在（404），请确认前后端版本一致'
  if (status >= 500) return '后端服务异常（500），请稍后重试或确认后端已启动'
  return `请求失败（HTTP ${status}）`
}

/** 清 token 并跳转登录页；用动态 import 避免 router ↔ store ↔ api 的循环依赖 */
export async function redirectToLogin(scope: AuthMode): Promise<void> {
  clearToken(scope === 'admin' ? 'admin' : 'user')
  try {
    // 同时清 Pinia 内存态，否则登录页守卫会被旧 store token 弹回原页
    const [{ useAuthStore }, { default: router }] = await Promise.all([
      import('@/stores/auth'),
      import('@/router'),
    ])
    const auth = useAuthStore()
    if (scope === 'admin') {
      auth.adminLogout()
    } else {
      auth.clearUser()
    }
    const current = router.currentRoute.value
    if (scope === 'admin') {
      if (!current.path.startsWith('/admin/login')) {
        await router.replace({ path: '/admin/login', query: { redirect: current.fullPath } })
      }
    } else if (current.path !== '/login') {
      await router.replace({ path: '/login', query: { redirect: current.fullPath } })
    }
  } catch {
    // 路由/store 尚未就绪时忽略，下一次请求/导航守卫会兜住
  }
}

const http = axios.create({
  // 跟随构建 base：dev/根路径部署 → /api；子路径构建（/sqlgen/）→ /sqlgen/api
  baseURL: `${import.meta.env.BASE_URL}api`,
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
})

// 请求拦截：自动附加 Bearer token
http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const internal = config as InternalConfig
  const scope = resolveAuthScope(internal)
  if (scope !== 'none') {
    const token = scope === 'admin' ? getAdminToken() : getUserToken()
    if (token !== '') config.headers.set('Authorization', `Bearer ${token}`)
  }
  return config
})

// 响应拦截：统一解包 + 错误提示
http.interceptors.response.use(
  (response: AxiosResponse) => {
    const envelope = response.data as ApiEnvelope<unknown> | null
    if (envelope !== null && typeof envelope === 'object' && 'code' in envelope) {
      if (envelope.code === 0) {
        // 解包后调用方拿到的就是 data 本体
        response.data = envelope.data
        return response
      }
      const message = envelope.msg !== '' ? envelope.msg : '请求失败'
      const internal = response.config as InternalConfig
      if (!internal.silent) ElMessage.error(message)
      return Promise.reject(new ApiError(message, envelope.code, response.status))
    }
    // 非统一响应体（如文件流）原样返回
    return response
  },
  async (error: AxiosError<ApiEnvelope<unknown>>) => {
    const status = error.response?.status ?? 0
    const envelope = error.response?.data
    const internal = error.config as InternalConfig | undefined

    if (status === 401) {
      const scope = resolveAuthScope(internal)
      if (!internal?.silent) ElMessage.error(envelope?.msg ?? '登录状态已失效，请重新登录')
      await redirectToLogin(scope)
      return Promise.reject(new ApiError(envelope?.msg ?? '登录状态已失效，请重新登录', 401, 401))
    }

    if (status === 403 && resolveAuthScope(internal) === 'admin') {
      await redirectToLogin('admin')
      const message = envelope?.msg ?? '无管理员权限，请重新输入管理员密码'
      if (!internal?.silent) ElMessage.error(message)
      return Promise.reject(new ApiError(message, 403, 403))
    }

    const message = envelope?.msg !== undefined && envelope.msg !== '' ? envelope.msg : friendlyErrorMessage(error)
    if (!internal?.silent) ElMessage.error(message)
    return Promise.reject(new ApiError(message, envelope?.code ?? status, status))
  },
)

/**
 * 统一请求方法：返回业务 data 本体。
 * 业务错误、HTTP 错误、网络错误都会抛 ApiError（message 可直接展示给用户）。
 */
export async function request<T>(config: ApiRequestConfig): Promise<T> {
  const response = await http.request<unknown>(config)
  return response.data as T
}

/**
 * 是否为「接口尚未实现」错误（404）。
 * 管理端 M3 接口在并行开发时可能 404，页面据此显示「接口开发中」友好提示而不是白屏。
 */
export function isApiNotFound(error: unknown): boolean {
  return error instanceof ApiError && (error.httpStatus === 404 || error.code === 404)
}

/** 把任意错误转成可展示的中文文案 */
export function isUnsupportedParamError(error: unknown): boolean {
  return error instanceof ApiError && error.code === 400 && error.message.includes('不支持的查询参数')
}

export function toErrorMessage(error: unknown, fallback = '请求失败，请稍后重试'): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error && error.message !== '') return error.message
  return fallback
}

export default http
