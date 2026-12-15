import type { ChatMessage, ChatStage } from '@/api/types'

/** 对话轮次状态：生成中 / 成功 / 失败 / 用户主动停止 */
export type ChatTurnStatus = 'generating' | 'done' | 'failed' | 'stopped'

/** 页面内一轮问答（用户问题 + 助手结果），不对应后端表结构 */
export interface ChatTurn {
  /** 本地自增 id，仅用于列表 key */
  id: number
  question: string
  status: ChatTurnStatus
  sessionId: number | null
  messageId: number | null
  message: ChatMessage | null
  errorMessage: string
  retryable: boolean
  /** 已收到的阶段事件（按到达顺序动态累加；AUTO 4 个、OFF/MANUAL 3 个） */
  stages: ChatStage[]
  /** 已耗时（毫秒），生成过程中由定时器刷新 */
  elapsedMs: number
  /** 请求开始时间（performance.now） */
  startedAt: number
  /** MANUAL 档位手动试跑 loading */
  verifying: boolean
  /** event:error 的业务码（429 表示额度用尽，不显示重试） */
  errorCode: number | null
}
