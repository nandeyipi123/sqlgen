/**
 * SSE 客户端（fetch + ReadableStream 手写解析）
 *
 * 为什么不用 EventSource：
 *   浏览器原生 EventSource 只支持 GET，无法携带 Authorization 请求头，
 *   而问答接口是 POST /api/chat/messages + Bearer token，因此必须手写。
 *
 * 关键点（对应 docs/04 §6 前端易错清单）：
 *   1. event: / data: 成对出现，空行分隔一个事件
 *   2. 一个网络 chunk 可能包含多个事件（粘包），也可能只包含半个事件（半包）
 *      → 用 TextDecoder(stream) + 行缓冲解析，绝不能按 chunk 直接 JSON.parse
 *   3. 收到 result 后必须主动关闭连接（reader.cancel()），否则后端 SseEmitter 不释放
 *   4. 支持 AbortController 取消；无事件超时（默认 90 秒）保护
 *
 * 用法示例：
 *   const controller = new AbortController()
 *   await ssePost<ChatStagePayload | ChatResultPayload>(
 *     '/api/chat/messages',
 *     { sessionId: 12, question: '上个月城东供电所的欠费客户清单' },
 *     {
 *       signal: controller.signal,
 *       onEvent: ({ event, data }) => {
 *         if (event === 'stage') { const payload = JSON.parse(data) as ChatStagePayload; ... }
 *         if (event === 'result') { const payload = JSON.parse(data) as ChatResultPayload; ... }
 *       },
 *       // 契约要求：拿到终态事件立刻断开，把连接让给后端
 *       shouldStop: ({ event }) => event === 'result' || event === 'error',
 *     },
 *   )
 *   // 用户点「停止」时：controller.abort()，ssePost 会抛出 AbortError（isAbortError(err) 为 true）
 */

import { ElMessage } from 'element-plus'

import { redirectToLogin } from '@/api/http'
import type { AuthScope } from './auth-storage'
import { getToken } from './auth-storage'

/** 解析出的单个 SSE 事件 */
export interface SseEvent {
  /** 事件名，缺省为 message */
  event: string
  /** data 原文（契约约定为单行 JSON 字符串，交给调用方 JSON.parse） */
  data: string
  /** 事件 id（后端未发送时为空） */
  id?: string
}

/** SSE 请求参数 */
export interface SseRequestOptions {
  /** 每个完整事件回调一次；回调抛错会中断整个流 */
  onEvent: (event: SseEvent) => void
  /** 取消信号（用户点击「停止」、路由离开等） */
  signal?: AbortSignal
  /** 收到某事件后主动停止并关闭连接（例如 result / error 终态事件） */
  shouldStop?: (event: SseEvent) => boolean
  /** 自定义请求头，与默认头合并 */
  headers?: Record<string, string>
  /** 使用哪个 token，默认 user；none 表示不带 Authorization */
  authScope?: AuthScope | 'none'
  /** 连接建立回调，可读取响应头 */
  onOpen?: (response: Response) => void
  /** 无数据超时（毫秒），默认 90 秒（契约：90s 无 result 则前端断开按失败处理）；<=0 关闭 */
  idleTimeoutMs?: number
}

/** SSE 相关错误（HTTP 状态非 2xx、网络不可达、超时等） */
export class SseError extends Error {
  /** HTTP 状态码，网络层错误时为 undefined */
  readonly status: number | undefined
  /** 后端返回的错误体（能解析时） */
  readonly payload: unknown

  constructor(message: string, status?: number, payload?: unknown, cause?: unknown) {
    super(message, { cause })
    this.name = 'SseError'
    this.status = status
    this.payload = payload
  }
}

/** 判断错误是否为主动取消（AbortController.abort()） */
export function isAbortError(error: unknown): boolean {
  return error instanceof Error && error.name === 'AbortError'
}

/**
 * SSE 增量解析器（纯逻辑，可脱离网络单独自测）
 *
 * 输入是 TextDecoder 解码后的字符串片段，输出是「已经完整收到」的事件。
 * 内部维护行缓冲：只有见到换行符才认为一行到齐，因此天然支持半包；
 * 一次 feed 可以返回多个事件，因此天然支持粘包。
 */
export class SseParser {
  private buffer = ''
  private eventName = ''
  private dataLines: string[] = []
  private lastEventId = ''
  private started = false

  /** 喂入一个解码后的 chunk，返回本次解析完成的事件 */
  feed(chunk: string): SseEvent[] {
    if (chunk === '') return []
    // 部分服务端会在流首输出 BOM，TextDecoder 通常已剥离，这里再兜底一次
    if (!this.started) {
      this.started = true
      if (chunk.charCodeAt(0) === 0xfeff) chunk = chunk.slice(1)
    }
    this.buffer += chunk

    const events: SseEvent[] = []
    // 逐行提取，保留最后一段可能不完整的行
    for (;;) {
      const match = /\r\n|\r|\n/.exec(this.buffer)
      if (match === null) break
      const index = match.index
      // 末尾单独一个 \r：可能是 \r\n 被拆到下一个 chunk，先等一等的
      if (match[0] === '\r' && index === this.buffer.length - 1) break
      const line = this.buffer.slice(0, index)
      const lineEnd = index + match[0].length
      this.buffer = this.buffer.slice(lineEnd)
      const event = this.processLine(line)
      if (event) events.push(event)
    }
    return events
  }

  /**
   * 流结束时调用：处理没有以空行收尾的最后一个事件（宽容模式）。
   * 契约规定后端每个事件都以空行结束，这里兜底是为了防止后端实现不规范时丢结果。
   */
  end(): SseEvent[] {
    const events: SseEvent[] = []
    if (this.buffer !== '') {
      const event = this.processLine(this.buffer)
      this.buffer = ''
      if (event) events.push(event)
    }
    const tail = this.dispatch()
    if (tail) events.push(tail)
    return events
  }

  /** 重置解析状态（复用实例时调用） */
  reset(): void {
    this.buffer = ''
    this.eventName = ''
    this.dataLines = []
    this.lastEventId = ''
    this.started = false
  }

  /** 处理一行（SSE 规范：空行 = 派发事件） */
  private processLine(line: string): SseEvent | null {
    if (line === '') return this.dispatch()
    // 以冒号开头的是注释（常用于 keep-alive），忽略
    if (line.startsWith(':')) return null

    const colon = line.indexOf(':')
    const field = colon === -1 ? line : line.slice(0, colon)
    let value = colon === -1 ? '' : line.slice(colon + 1)
    // 规范：冒号后的第一个空格属于分隔符，不属于内容
    if (value.startsWith(' ')) value = value.slice(1)

    switch (field) {
      case 'event':
        this.eventName = value
        break
      case 'data':
        this.dataLines.push(value)
        break
      case 'id':
        // 按规范忽略含 NUL 的 id
        if (!value.includes('\u0000')) this.lastEventId = value
        break
      case 'retry':
        // 本客户端不做自动重连，忽略
        break
      default:
        // 未知字段按规范忽略
        break
    }
    return null
  }

  /** 派发当前累积的事件 */
  private dispatch(): SseEvent | null {
    if (this.dataLines.length === 0) {
      // 只有 event: 没有 data: 的事件不产生输出
      this.eventName = ''
      return null
    }
    const event: SseEvent = {
      event: this.eventName || 'message',
      data: this.dataLines.join('\n'),
    }
    if (this.lastEventId !== '') event.id = this.lastEventId
    this.eventName = ''
    this.dataLines = []
    return event
  }
}

/** 构造默认请求头（带 Bearer token） */
function buildHeaders(authScope: AuthScope | 'none' | undefined, extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  }
  const scope = authScope ?? 'user'
  if (scope !== 'none') {
    const token = getToken(scope)
    if (token) headers.Authorization = `Bearer ${token}`
  }
  return { ...headers, ...extra }
}

/** 把非 2xx 响应转成中文错误 */
async function buildHttpError(response: Response): Promise<SseError> {
  let message = `请求失败（HTTP ${response.status}）`
  let payload: unknown
  try {
    const text = await response.text()
    if (text.trim() !== '') {
      try {
        const parsed: unknown = JSON.parse(text)
        payload = parsed
        if (typeof parsed === 'object' && parsed !== null) {
          const record = parsed as Record<string, unknown>
          const msg = typeof record.msg === 'string' ? record.msg : typeof record.detail === 'string' ? record.detail : ''
          if (msg !== '') message = msg
        }
      } catch {
        message = text.trim().slice(0, 200)
      }
    }
  } catch {
    // 读响应体失败则保留默认文案
  }
  if (response.status === 401) message = '登录状态已失效，请重新登录'
  if (response.status === 403) message = '无管理员权限'
  if (response.status === 429) message = message || '请求过于频繁，请稍后再试'
  // Vite 代理在后端未启动时返回 502/503/504（空响应体）
  if (response.status === 502 || response.status === 503 || response.status === 504) {
    message = '无法连接服务，请确认后端已启动（http://127.0.0.1:8080）'
  }
  return new SseError(message, response.status, payload)
}

/**
 * 发起 POST SSE 请求并逐事件回调。
 *
 * 正常结束（服务端关闭 / shouldStop 命中）时 resolve；
 * 网络错误、HTTP 错误、超时抛 SseError；调用方 abort() 抛 AbortError。
 */
export async function ssePost(url: string, body: unknown, options: SseRequestOptions): Promise<void> {
  const timeoutMs = options.idleTimeoutMs ?? 90_000
  const controller = new AbortController()
  const externalSignal = options.signal
  let timedOut = false
  let timer: ReturnType<typeof setTimeout> | undefined

  const onExternalAbort = (): void => {
    controller.abort(externalSignal?.reason)
  }
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason)
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true })
    }
  }

  // 每收到一个 chunk 就重置计时器：整条流水线 90 秒内必须有事件
  const resetTimer = (): void => {
    if (timer !== undefined) clearTimeout(timer)
    if (timeoutMs > 0) {
      timer = setTimeout(() => {
        timedOut = true
        controller.abort()
      }, timeoutMs)
    }
  }

  let reader: ReadableStreamDefaultReader<Uint8Array> | undefined

  try {
    resetTimer()
    const response = await fetch(url, {
      method: 'POST',
      headers: buildHeaders(options.authScope, options.headers),
      body: JSON.stringify(body),
      signal: controller.signal,
      cache: 'no-store',
    })

    if (!response.ok) {
      const httpError = await buildHttpError(response)
      if (response.status === 401 && options.authScope !== 'none') {
        const scope = options.authScope ?? (url.includes('/admin') ? 'admin' : 'user')
        ElMessage.error(httpError.message)
        await redirectToLogin(scope)
      }
      throw httpError
    }
    if (response.body === null) throw new SseError('当前浏览器不支持流式响应（ReadableStream 不可用）')

    options.onOpen?.(response)

    reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    const parser = new SseParser()

    for (;;) {
      resetTimer()
      const { done, value } = await reader.read()
      if (done) break
      const text = decoder.decode(value, { stream: true })
      if (!deliver(parser.feed(text), options)) return
    }

    // 解码器尾部残余 + 宽容收尾（无结尾空行的事件）
    const tailText = decoder.decode()
    if (tailText !== '' && !deliver(parser.feed(tailText), options)) return
    deliver(parser.end(), options)
  } catch (error) {
    if (timedOut) {
      throw new SseError(`等待服务端响应超时（${Math.round(timeoutMs / 1000)} 秒），请重试`, undefined, undefined, error)
    }
    if (isAbortError(error)) throw error
    if (error instanceof SseError) throw error
    if (error instanceof TypeError) {
      // fetch 网络层失败（后端没起、代理不通、连接被拒）
      throw new SseError('无法连接服务，请确认后端已启动（http://127.0.0.1:8080）', undefined, undefined, error)
    }
    throw error
  } finally {
    if (timer !== undefined) clearTimeout(timer)
    externalSignal?.removeEventListener('abort', onExternalAbort)
    if (reader) {
      // 契约要求：结束（含收到 result 提前结束）必须释放连接
      try {
        await reader.cancel()
      } catch {
        // 连接已关闭时 cancel 可能抛错，忽略
      }
    }
  }
}

/** 依次派发事件；shouldStop 命中返回 false 表示停止读取 */
function deliver(events: SseEvent[], options: SseRequestOptions): boolean {
  for (const event of events) {
    options.onEvent(event)
    if (options.shouldStop?.(event)) return false
  }
  return true
}
