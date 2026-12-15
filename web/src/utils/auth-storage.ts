/**
 * 登录态本地存储（单一数据源）
 *
 * axios 拦截器、Pinia store、SSE 客户端都从这里读写 token，避免多处硬编码 key
 * 或相互 import 形成循环依赖。localStorage 不可用（隐私模式等）时静默降级。
 */

/** 本地存储键名 */
const STORAGE_KEYS = {
  userToken: 'sqlgen.userToken',
  operatorName: 'sqlgen.operatorName',
  adminToken: 'sqlgen.adminToken',
  adminExpireAt: 'sqlgen.adminExpireAt',
} as const

/** 普通用户 / 管理员 */
export type AuthScope = 'user' | 'admin'

function readKey(key: string): string {
  try {
    return window.localStorage.getItem(key) ?? ''
  } catch {
    return ''
  }
}

function writeKey(key: string, value: string): void {
  try {
    if (value === '') {
      window.localStorage.removeItem(key)
    } else {
      window.localStorage.setItem(key, value)
    }
  } catch {
    // 隐私模式 / 存储配额不足：忽略，当前会话内仍可用内存态
  }
}

/** 读取普通用户 token（未登录返回空串） */
export function getUserToken(): string {
  return readKey(STORAGE_KEYS.userToken)
}

/** 写入普通用户 token（传空串即清除） */
export function setUserToken(token: string): void {
  writeKey(STORAGE_KEYS.userToken, token)
}

/** 读取管理员 token（未登录返回空串） */
export function getAdminToken(): string {
  return readKey(STORAGE_KEYS.adminToken)
}

/** 写入管理员 token（传空串即清除） */
export function setAdminToken(token: string): void {
  writeKey(STORAGE_KEYS.adminToken, token)
}

/** 按作用域读取 token */
export function getToken(scope: AuthScope): string {
  return scope === 'admin' ? getAdminToken() : getUserToken()
}

/** 按作用域清除 token */
export function clearToken(scope: AuthScope): void {
  writeKey(scope === 'admin' ? STORAGE_KEYS.adminToken : STORAGE_KEYS.userToken, '')
  if (scope === 'admin') writeKey(STORAGE_KEYS.adminExpireAt, '')
}

/** 读取管理员 token 过期时间（后端格式 yyyy-MM-dd HH:mm:ss，未记录返回空串） */
export function getAdminExpireAt(): string {
  return readKey(STORAGE_KEYS.adminExpireAt)
}

/** 写入管理员 token 过期时间 */
export function setAdminExpireAt(expireAt: string): void {
  writeKey(STORAGE_KEYS.adminExpireAt, expireAt)
}

/** 读取使用人姓名（登录时填写，用于历史与统计） */
export function getOperatorName(): string {
  return readKey(STORAGE_KEYS.operatorName)
}

/** 写入使用人姓名 */
export function setOperatorName(name: string): void {
  writeKey(STORAGE_KEYS.operatorName, name)
}

/** 清除全部登录态（普通 token + 管理员 token + 姓名） */
export function clearAllAuth(): void {
  writeKey(STORAGE_KEYS.userToken, '')
  writeKey(STORAGE_KEYS.adminToken, '')
  writeKey(STORAGE_KEYS.adminExpireAt, '')
  writeKey(STORAGE_KEYS.operatorName, '')
}
