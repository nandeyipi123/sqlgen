/** 认证接口（docs/04 §2） */

import { request } from './http'
import type { AdminLoginResult, LoginResult } from './types'

/** 普通用户登录：共享密码 + 使用人姓名 */
export function login(password: string, operatorName: string): Promise<LoginResult> {
  return request<LoginResult>({
    url: '/auth/login',
    method: 'post',
    data: { password, operatorName },
    authScope: 'none',
    // 登录失败由页面内联展示，不再叠加全局 toast
    silent: true,
  })
}

/** 管理员二次登录 */
export function adminLogin(password: string): Promise<AdminLoginResult> {
  return request<AdminLoginResult>({
    url: '/auth/admin-login',
    method: 'post',
    data: { password },
    authScope: 'none',
    silent: true,
  })
}

/** 退出登录（后端 token 失效；本地清理由 store 负责） */
export function logout(): Promise<void> {
  return request<void>({
    url: '/auth/logout',
    method: 'post',
    silent: true,
  })
}
