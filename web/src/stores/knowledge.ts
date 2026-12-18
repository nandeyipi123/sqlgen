/**
 * 多知识库状态（M5）
 *
 * - 顶部切换器写 currentKbId（持久化 localStorage）
 * - 会话一旦建立就锁定知识库：追问不能换库，切换器会提示先新建会话
 * - 管理端页面（字段审核/表池/口径/组织）也读 currentKbId 作为当前库
 */

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { getKnowledgeBases } from '@/api/knowledge'
import { toErrorMessage } from '@/api/http'
import type { KnowledgeBase } from '@/api/types'

const STORAGE_KEY = 'sqlgen.currentKbId'

/** 会话锁：当前会话绑定的知识库 */
export interface SessionKbLock {
  sessionId: number
  kbId: number
}

function readStoredKbId(): number {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    const value = raw === null ? Number.NaN : Number(raw)
    return Number.isFinite(value) && value > 0 ? value : 2
  } catch {
    return 2
  }
}

export const useKnowledgeStore = defineStore('knowledge', () => {
  const list = ref<KnowledgeBase[]>([])
  const loading = ref(false)
  const error = ref('')
  const currentKbId = ref<number>(readStoredKbId())
  /** 当前会话锁；null 表示还没有会话或已新建会话 */
  const sessionLock = ref<SessionKbLock | null>(null)
  let inFlight: Promise<void> | null = null

  const currentKb = computed<KnowledgeBase | null>(
    () =>
      list.value.find((item) => item.id === currentKbId.value) ??
      list.value.find((item) => item.isDefault) ??
      list.value[0] ??
      null,
  )

  function persist(kbId: number): void {
    try {
      window.localStorage.setItem(STORAGE_KEY, String(kbId))
    } catch {
      // 忽略
    }
  }

  async function load(force = false): Promise<void> {
    if (!force && list.value.length > 0) return
    if (!force && inFlight !== null) return inFlight
    loading.value = true
    const task = (async () => {
      try {
        const result = await getKnowledgeBases()
        list.value = result
        if (result.length > 0 && !result.some((item) => item.id === currentKbId.value)) {
          const preferred = result.find((item) => item.isDefault) ?? result[0]
          currentKbId.value = preferred.id
          persist(currentKbId.value)
        }
        error.value = ''
      } catch (err) {
        error.value = toErrorMessage(err, '加载知识库列表失败')
      } finally {
        loading.value = false
        inFlight = null
      }
    })()
    inFlight = task
    return task
  }

  /** 直接设置当前知识库（不校验会话锁，历史会话还原时使用） */
  function setCurrentKbId(kbId: number): void {
    currentKbId.value = kbId
    persist(kbId)
  }

  /** 用户主动切换：会话已锁定时不允许换库，返回 false */
  function trySwitchKb(kbId: number): boolean {
    const lock = sessionLock.value
    if (lock !== null && lock.kbId !== kbId) return false
    setCurrentKbId(kbId)
    return true
  }

  /** 会话建立后锁定知识库 */
  function lockSession(sessionId: number, kbId: number | null | undefined): void {
    if (typeof kbId === 'number' && kbId > 0) {
      sessionLock.value = { sessionId, kbId }
    }
  }

  /** 新建会话 / 离开对话页时解锁 */
  function unlockSession(): void {
    sessionLock.value = null
  }

  /** 展示知识库名称 */
  function kbName(kbId: number | null | undefined): string {
    if (kbId === null || kbId === undefined) return '未知知识库'
    const found = list.value.find((item) => item.id === kbId)
    if (found !== undefined) return found.displayName
    return `知识库 ${kbId}`
  }

  return {
    list,
    loading,
    error,
    currentKbId,
    sessionLock,
    currentKb,
    load,
    setCurrentKbId,
    trySwitchKb,
    lockSession,
    unlockSession,
    kbName,
  }
})
