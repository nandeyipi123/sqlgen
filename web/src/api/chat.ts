/**
 * 问答接口（docs/04 §3.1 / §3.2）
 *
 * - streamChat：SSE 流式问答，事件协议严格按契约 stage/result/error
 * - verifyMessage：MANUAL 档位手动试跑
 *
 * 开发环境可通过 VITE_USE_MOCK=true 把请求交给 src/mocks/chat.ts 回放，
 * mock 模块用动态 import 引入，生产构建（import.meta.env.DEV 恒为 false）会被剔除。
 */

import { request } from './http'
import type { SqlReviewItem, SubmitReviewPayload, VerifyResult } from './types'
import { ssePost, type SseEvent } from '@/utils/sse'

/** 发起问答的请求体（sessionId 为空表示新建会话） */
export interface ChatStreamPayload {
  sessionId: number | null
  /** 新会话指定知识库；追问不能换库（传了不同值后端会 400） */
  knowledgeBaseId?: number | null
  question: string
}

/** 流式问答选项 */
export interface ChatStreamOptions {
  signal?: AbortSignal
  /** 每个完整 SSE 事件回调一次 */
  onEvent: (event: SseEvent) => void
  /** 命中终态事件（result/error）后主动断开连接 */
  shouldStop?: (event: SseEvent) => boolean
}

/** 流式问答：内部直接调用 utils/sse.ts 的 ssePost；开发 mock 分支在生产构建中会被静态剔除 */
export async function streamChat(payload: ChatStreamPayload, options: ChatStreamOptions): Promise<void> {
  // 注意：条件必须内联写死，Vite 构建时 import.meta.env.DEV 会被替换为 false，
  // 整个分支（含 dynamic import）会被 tree-shake 掉，保证产物中不含 mock 代码。
  if (import.meta.env.DEV && import.meta.env.VITE_USE_MOCK === 'true') {
    const { streamMockChat } = await import('@/mocks/chat')
    return streamMockChat(payload, options)
  }
  // 只把非空字段发给后端，保持请求体干净
  const body: Record<string, unknown> = { sessionId: payload.sessionId, question: payload.question }
  if (payload.knowledgeBaseId !== undefined && payload.knowledgeBaseId !== null) {
    body.knowledgeBaseId = payload.knowledgeBaseId
  }
  // SSE 路径同样跟随构建 base：dev/根路径 → /api/chat/messages；子路径 → /sqlgen/api/chat/messages
  return ssePost(`${import.meta.env.BASE_URL}api/chat/messages`, body, options)
}

/** MANUAL 档位手动试跑（契约 §3.2）；SKIPPED 档位不要调用（会返回 400） */
export async function verifyMessage(id: number): Promise<VerifyResult> {
  if (import.meta.env.DEV && import.meta.env.VITE_USE_MOCK === 'true') {
    const { mockVerifyMessage } = await import('@/mocks/chat')
    return mockVerifyMessage(id)
  }
  return request<VerifyResult>({
    url: `/chat/messages/${id}/verify`,
    method: 'post',
    silent: true,
  })
}

/** 存为范例的请求体 */
export interface SaveExamplePayload {
  question?: string
  domain?: string
}

/** 存为范例的返回 */
export interface SaveExampleResult {
  exampleId: number
  /** 范例 SQL 引用了系统不存在的表（M19/M29） */
  missingTables?: string[]
  /** 自动纳入核心池的表（M29） */
  poolAddedTables?: string[]
  /** 字典存在但没有字段、无法自动入池的表（M29） */
  noColumnTables?: string[]
}

/**
 * 把一条满意的回答存为范例（few-shot 沉淀，越用越准）
 * 后端接口上线前会返回 404，调用方按 isApiNotFound 处理。
 */
export function saveChatExample(messageId: number, payload: SaveExamplePayload = {}): Promise<SaveExampleResult> {
  return request<SaveExampleResult>({
    url: `/chat/messages/${messageId}/save-example`,
    method: 'post',
    data: payload,
    silent: true,
  })
}

/** 标记待优化：把 AI 回复提交给管理员审查（userNote 必填） */
export function submitChatReview(messageId: number, payload: SubmitReviewPayload): Promise<SqlReviewItem> {
  return request<SqlReviewItem>({
    url: `/chat/messages/${messageId}/review`,
    method: 'post',
    data: payload,
    silent: true,
  })
}
