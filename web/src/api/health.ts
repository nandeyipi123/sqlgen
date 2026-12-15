/** 健康检查接口（docs/04 §2） */

import { request } from './http'
import type { HealthResult } from './types'

/** 获取服务健康状态；登录页据此提示「后端未启动 / 未配置大模型」 */
export function getHealth(): Promise<HealthResult> {
  return request<HealthResult>({
    url: '/health',
    method: 'get',
    authScope: 'none',
    silent: true,
  })
}
