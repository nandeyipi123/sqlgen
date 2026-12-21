/**
 * 问题审查状态：当前知识库待处理数（管理端侧边栏红点角标共享）
 */

import { ref } from 'vue'
import { defineStore } from 'pinia'

import { getAdminReviewSummary } from '@/api/admin'

export const useReviewStore = defineStore('review', () => {
  /** 当前知识库待处理审查数 */
  const pendingCount = ref<number>(0)

  /** 拉取待处理数；失败静默归零，不影响页面渲染 */
  async function refreshPendingCount(dsId?: number): Promise<void> {
    try {
      const summary = await getAdminReviewSummary(dsId)
      const count = summary !== null && typeof summary === 'object' ? summary.pending : 0
      pendingCount.value = typeof count === 'number' && Number.isFinite(count) && count > 0 ? count : 0
    } catch {
      pendingCount.value = 0
    }
  }

  /** 审查页用列表返回的 counts.PENDING 直接同步，减少多余请求 */
  function setPendingCount(n: number): void {
    pendingCount.value = typeof n === 'number' && Number.isFinite(n) && n > 0 ? n : 0
  }

  return {
    pendingCount,
    refreshPendingCount,
    setPendingCount,
  }
})
