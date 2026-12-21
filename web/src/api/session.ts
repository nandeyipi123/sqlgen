/** 会话历史接口（docs/04 §3.2） */

import { isUnsupportedParamError, request } from './http'
import type { ChatSession, PagedList, SessionMessagesResult } from './types'

/**
 * 我的会话列表（分页）
 * M13 起后端会话列表按 dsId 过滤（不传默认示例库），所以前端按知识库逐个查再合并，
 * 保证默认显示「全部会话」并带库名标签。后端不认识 dsId 时自动降级。
 */
export async function getSessions(
  page = 1,
  size = 50,
  dsId?: number,
): Promise<PagedList<ChatSession> & { dsScoped: boolean }> {
  if (dsId !== undefined) {
    try {
      const result = await request<PagedList<ChatSession>>({
        url: '/chat/sessions',
        method: 'get',
        params: { page, size, dsId },
        silent: true,
      })
      return { ...result, dsScoped: true }
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[chat/sessions] 后端暂不支持 dsId，已降级查询', error)
    }
  }
  const result = await request<PagedList<ChatSession>>({
    url: '/chat/sessions',
    method: 'get',
    params: { page, size },
    silent: true,
  })
  return { ...result, dsScoped: false }
}

/** 会话全部消息（USER / ASSISTANT 混排） */
export function getSessionMessages(sessionId: number): Promise<SessionMessagesResult> {
  return request<SessionMessagesResult>({
    url: `/chat/sessions/${sessionId}/messages`,
    method: 'get',
    silent: true,
  })
}

/** 删除会话 */
export function deleteSession(sessionId: number): Promise<void> {
  return request<void>({
    url: `/chat/sessions/${sessionId}`,
    method: 'delete',
    silent: true,
  })
}
