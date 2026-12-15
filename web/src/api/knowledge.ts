/** 知识库列表（多知识库切换） */

import { request } from './http'
import type { KnowledgeBase } from './types'

/** 当前可用的知识库（前台/管理端均可访问） */
export function getKnowledgeBases(): Promise<KnowledgeBase[]> {
  return request<KnowledgeBase[]>({ url: '/knowledge-bases', method: 'get', silent: true })
}
