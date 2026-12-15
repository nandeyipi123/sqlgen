/**
 * 登录态 store
 *
 * 普通用户 token 与管理员 token 相互独立（docs/04 §6.8），
 * 全部持久化到 localStorage，刷新页面保持登录。
 */

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import * as authApi from '@/api/auth'
import {
  clearAllAuth,
  clearToken,
  getAdminExpireAt,
  getAdminToken,
  getOperatorName,
  getUserToken,
  setAdminExpireAt,
  setAdminToken,
  setOperatorName,
  setUserToken,
} from '@/utils/auth-storage'
import { parseBackendDateTime } from '@/utils/format'

/** 管理员 token 是否已过期（没记录过期时间时按未过期处理） */
function isExpireAtPassed(expireAt: string): boolean {
  const timestamp = parseBackendDateTime(expireAt)
  return timestamp !== null && timestamp <= Date.now()
}

export const useAuthStore = defineStore('auth', () => {
  /** 普通用户 token（空串 = 未登录） */
  const userToken = ref<string>(getUserToken())
  /** 管理员 token（空串 = 未通过管理员密码验证） */
  const adminToken = ref<string>(getAdminToken())
  /** 管理员 token 过期时间（后端格式 yyyy-MM-dd HH:mm:ss） */
  const adminExpireAt = ref<string>(getAdminExpireAt())
  /** 使用人姓名（登录时填写，顶部展示 & 用于历史统计） */
  const operatorName = ref<string>(getOperatorName())

  /** 是否已登录前台 */
  const isLoggedIn = computed<boolean>(() => userToken.value !== '')
  /** 是否已通过管理员验证（过期视为未验证） */
  const isAdmin = computed<boolean>(
    () => adminToken.value !== '' && !isExpireAtPassed(adminExpireAt.value),
  )

  /** 普通登录 */
  async function login(password: string, name: string): Promise<void> {
    const result = await authApi.login(password, name)
    userToken.value = result.token
    operatorName.value = result.operatorName !== '' ? result.operatorName : name
    setUserToken(result.token)
    setOperatorName(operatorName.value)
  }

  /** 管理员登录 */
  async function adminLogin(password: string): Promise<void> {
    const result = await authApi.adminLogin(password)
    adminToken.value = result.adminToken
    adminExpireAt.value = result.expireAt
    setAdminToken(result.adminToken)
    setAdminExpireAt(result.expireAt)
  }

  /** 只清前台用户态（不动管理员 token；401 时用） */
  function clearUser(): void {
    userToken.value = ''
    operatorName.value = ''
    clearToken('user')
    setOperatorName('')
  }

  /** 退出前台：通知后端让 token 失效（失败也允许本地退出） */
  async function logout(): Promise<void> {
    try {
      await authApi.logout()
    } catch {
      // 后端不可达时仍允许本地退出
    }
    clearUser()
  }

  /** 退出管理端（不影响前台登录态） */
  function adminLogout(): void {
    adminToken.value = ''
    adminExpireAt.value = ''
    clearToken('admin')
  }

  /** 管理员 token 剩余毫秒数；无过期时间返回 null */
  function adminRemainingMs(): number | null {
    const timestamp = parseBackendDateTime(adminExpireAt.value)
    if (timestamp === null) return null
    return timestamp - Date.now()
  }

  /** 清空全部登录态（如切换使用人） */
  function clearAll(): void {
    userToken.value = ''
    adminToken.value = ''
    adminExpireAt.value = ''
    operatorName.value = ''
    clearAllAuth()
  }

  return {
    userToken,
    adminToken,
    adminExpireAt,
    operatorName,
    isLoggedIn,
    isAdmin,
    login,
    adminLogin,
    logout,
    clearUser,
    adminLogout,
    adminRemainingMs,
    clearAll,
  }
})
