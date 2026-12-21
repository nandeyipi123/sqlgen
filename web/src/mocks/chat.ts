/**
 * ⚠️ 仅开发环境使用的问答 mock（生产构建会被动态 import 判定剔除）
 *
 * 开启方式：web/.env.development.local 写 VITE_USE_MOCK=true 后 npm run dev
 *
 * 事件格式严格回放 docs/04-接口契约.md §3.1 / §3.3：
 *   AUTO 档位      → 4 个 stage（RECALL / GENERATING / VALIDATING / VERIFYING）
 *   OFF / MANUAL   → 3 个 stage（没有 VERIFYING）
 *   result.message → 含 rowCountCapped（实际 > 2000 时为 true）
 *   event:error    → 含 code（429 = 当日额度用尽，前端不显示重试）
 *
 * 注意：mock 回放的是「已经解析好的 SSE 事件」，真实网络层的粘包/半包解析
 * 由 utils/sse.ts 负责，可在 /dev/sse 自测页验证。
 */

import type {
  ChatErrorPayload,
  ChatMessage,
  ChatResultPayload,
  ChatStagePayload,
  TableCell,
  VerifyResult,
} from '@/api/types'
import type { ChatStreamOptions, ChatStreamPayload } from '@/api/chat'

/** mock 场景（开发面板可切换） */
export type MockScenario =
  | 'ok'
  | 'empty'
  | 'exec-error'
  | 'low-confidence'
  | 'skipped'
  | 'unverified'
  | 'datasource-down'
  | 'capped'
  | 'quota-error'
  | 'sse-error'

export interface MockScenarioOption {
  value: MockScenario
  label: string
}

export const MOCK_SCENARIOS: ReadonlyArray<MockScenarioOption> = [
  { value: 'ok', label: '正常出数' },
  { value: 'empty', label: '查询成功 0 行' },
  { value: 'exec-error', label: '执行报错' },
  { value: 'low-confidence', label: '低置信度' },
  { value: 'skipped', label: 'OFF 未验证(3 阶段)' },
  { value: 'unverified', label: '待验证(手动)' },
  { value: 'datasource-down', label: '业务库不可用' },
  { value: 'capped', label: '截断(2000+)' },
  { value: 'quota-error', label: '额度用尽(429)' },
  { value: 'sse-error', label: '生成失败(error)' },
]

/** 业务库连不上时后端给的中文错误（docs/04 §3.3：SKIPPED + execError，不是 ERROR） */
const DATASOURCE_ERROR =
  "业务库连接失败：Can't connect to MySQL server on '127.0.0.1:3306'（连接超时），已降级为只生成不验证"

const SCENARIO_STORAGE_KEY = 'sqlgen.mockScenario'
const MOCK_SESSION_ID = 12
const MOCK_MESSAGE_ID = 101
const STAGE_DELAY_MS = 450
const RESULT_DELAY_MS = 600

// ---------------------------------------------------------------------------
// 场景状态（localStorage 持久化，刷新后保持所选场景）
// ---------------------------------------------------------------------------

function isScenario(value: string | null): value is MockScenario {
  return value !== null && MOCK_SCENARIOS.some((item) => item.value === value)
}

let currentScenario: MockScenario = readStoredScenario()

function readStoredScenario(): MockScenario {
  try {
    const stored = window.localStorage.getItem(SCENARIO_STORAGE_KEY)
    if (isScenario(stored)) return stored
  } catch {
    // 隐私模式下忽略
  }
  return 'ok'
}

/** 当前 mock 场景 */
export function getMockScenario(): MockScenario {
  return currentScenario
}

/** 切换 mock 场景（非法值忽略） */
export function setMockScenario(value: string): void {
  if (!isScenario(value)) return
  currentScenario = value
  try {
    window.localStorage.setItem(SCENARIO_STORAGE_KEY, value)
  } catch {
    // 忽略存储失败
  }
}

// ---------------------------------------------------------------------------
// 假数据（全部是 docs/04 §3.1 的字段；rows 最多 10 行预览）
// ---------------------------------------------------------------------------

const BASE_COLUMNS: string[] = ['客户编号', '客户名称', '供电所', '账期', '欠费金额']

/** 示例库已扩充到 240 客户 / 4248 行，此处按真实量级给出 10 行预览（总行数 20） */
const BASE_ROWS: TableCell[][] = [
  ['3700000007', '宁波城东塑料股份有限公司', 'YC', '202610', 1526.63],
  ['3700000011', '宁波城东电子有限公司', 'YC', '202610', 872.41],
  ['3700000044', '华芳', 'YC', '202610', 151.33],
  ['3700000069', '宁波东城五金制品有限公司', 'YC', '202610', 96.8],
  ['3700000088', '宁波市城东建筑工程有限公司', 'YC', '202610', 76.25],
  [
    '3700000126',
    '宁波市鄞州区城东街道某某社区居民委员会集体资产经营服务中心有限责任公司第一分公司（普通合伙）',
    'YC',
    '202610',
    68.42,
  ],
  ['3700000153', '宁波城东汽车配件有限公司', 'YC', '202610', 52.1],
  ['3700000198', '宁波城东纺织有限公司', 'YC', '202610', 47.65],
  ['3700000204', '城东街道便民服务中心', 'YC', '202610', 33.2],
  ['3700000231', '宁波城东包装材料有限公司', 'YC', '202610', 18.9],
]

const BASE_SQL = `SELECT a.khbh AS 客户编号,
       a.khmc AS 客户名称,
       a.gds  AS 供电所,
       b.ym   AS 账期,
       b.qfje AS 欠费金额
FROM c_khxx a
JOIN c_ysdf b ON a.khbh = b.khbh
WHERE a.gds = 'YC'
  AND b.ym = '202610'
  AND b.qfje > 0
ORDER BY b.qfje DESC`

// 故意引用不存在字段，模拟「执行报错」场景
const ERROR_SQL = `SELECT a.khbh AS 客户编号,
       a.khmc AS 客户名称,
       a.gds_code AS 供电所代码,
       b.qfje AS 欠费金额
FROM c_khxx a
JOIN c_ysdf b ON a.khbh = b.khbh
WHERE a.gds_code = 'YC'
  AND b.qfje > 0`

function formatDateTime(date: Date): string {
  const pad = (value: number): string => String(value).padStart(2, '0')
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ` +
    `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
  )
}

function buildMessage(question: string, scenario: MockScenario): ChatMessage {
  const base: ChatMessage = {
    id: MOCK_MESSAGE_ID,
    question,
    sql: BASE_SQL,
    explain:
      '按账期筛选应收电费表（c_ysdf），关联客户基本信息表（c_khxx）取客户名称与供电所；' +
      "gds='YC' 表示城东供电所，qfje>0 表示存在欠费。",
    assumptions: ['认为欠费指 c_ysdf.qfje > 0', "认为「上个月」指账期 ym='202610'"],
    tables: ['c_khxx', 'c_ysdf'],
    confidence: 0.86,
    execStatus: 'OK',
    execError: null,
    rowCount: 20,
    rowCountCapped: false,
    columns: BASE_COLUMNS,
    rows: BASE_ROWS,
    repairRounds: 0,
    elapsedMs: 11320,
    createdAt: formatDateTime(new Date()),
  }

  switch (scenario) {
    case 'empty':
      return {
        ...base,
        confidence: 0.78,
        rowCount: 0,
        rows: [],
        elapsedMs: 8940,
        explain: '按账期与供电所筛选应收电费表并关联客户表；当前条件下没有欠费记录，返回 0 行。',
      }
    case 'exec-error':
      return {
        ...base,
        sql: ERROR_SQL,
        confidence: 0.72,
        execStatus: 'ERROR',
        execError:
          "SQL 语法校验通过，但执行报错：Unknown column 'a.gds_code' in 'field list'（已尝试自动修复 2 次）",
        rowCount: null,
        columns: [],
        rows: [],
        repairRounds: 2,
        elapsedMs: 15870,
        explain:
          '按账期筛选应收电费表并关联客户表；字段 gds_code 在客户表中不存在，自动修复后仍未通过执行验证。',
      }
    case 'low-confidence':
      return {
        ...base,
        confidence: 0.42,
        rowCount: 20,
        elapsedMs: 12450,
        assumptions: [
          "「城东」按 gds='YC' 处理，若你指的是城东台区，请补充台区名称",
          '认为欠费指 c_ysdf.qfje > 0',
        ],
        explain:
          '按账期筛选应收电费表并关联客户表；「城东」存在「供电所」与「台区」两种理解，本次按供电所口径生成，供数前请核对。',
      }
    case 'skipped':
      return {
        ...base,
        execStatus: 'SKIPPED',
        rowCount: null,
        columns: [],
        rows: [],
        confidence: 0.83,
        elapsedMs: 6210,
        explain: '按账期筛选应收电费表并关联客户表；当前试跑档位为 OFF，未执行验证，SQL 未经执行确认。',
      }
    case 'unverified':
      return {
        ...base,
        execStatus: 'UNVERIFIED',
        rowCount: null,
        columns: [],
        rows: [],
        confidence: 0.8,
        elapsedMs: 7040,
        explain:
          '按账期筛选应收电费表并关联客户表；当前试跑档位为 MANUAL，生成完成但尚未执行，可点击「验证一下」手动试跑。',
      }
    case 'datasource-down':
      return {
        ...base,
        execStatus: 'SKIPPED',
        execError: DATASOURCE_ERROR,
        rowCount: null,
        columns: [],
        rows: [],
        confidence: 0.81,
        elapsedMs: 6820,
        explain: '按账期筛选应收电费表并关联客户表；业务库连接失败，已降级为只生成不验证。',
      }
    case 'capped':
      return {
        ...base,
        rowCount: 2000,
        rowCountCapped: true,
        elapsedMs: 13200,
        explain:
          '按账期筛选应收电费表并关联客户表；命中行数超过 2000，执行时已按 2000 行截断统计，预览仅展示前 10 行。',
      }
    default:
      return base
  }
}

// ---------------------------------------------------------------------------
// SSE 事件回放
// ---------------------------------------------------------------------------

/** 当前场景对应的 stage 事件数量：AUTO=4，OFF/MANUAL=3（契约 §3.3） */
function stageKeysFor(scenario: MockScenario): ChatStagePayload['stage'][] {
  switch (scenario) {
    // 生成失败 / 额度用尽：还没走到试跑就中断
    case 'sse-error':
    case 'quota-error':
      return ['RECALL', 'GENERATING']
    // OFF / MANUAL 不试跑，不发送 VERIFYING
    case 'skipped':
    case 'unverified':
    case 'datasource-down':
      return ['RECALL', 'GENERATING', 'VALIDATING']
    default:
      return ['RECALL', 'GENERATING', 'VALIDATING', 'VERIFYING']
  }
}

const STAGE_MESSAGES: Record<string, string> = {
  RECALL: '正在匹配表结构...',
  GENERATING: '正在生成 SQL...',
  VALIDATING: '校验字段合法性...',
  VERIFYING: '试跑验证中...',
}

function buildStageEvents(payload: ChatStreamPayload, scenario: MockScenario): ChatStagePayload[] {
  const sessionId = payload.sessionId ?? MOCK_SESSION_ID
  // 严格按契约样例：sessionId 只在第一个事件给出，messageId 在生成阶段给出
  return stageKeysFor(scenario).map((stage, index) => {
    const isFirst = index === 0
    return {
      stage,
      msg: STAGE_MESSAGES[stage] ?? '处理中...',
      ...(isFirst ? { sessionId } : {}),
      messageId: isFirst ? null : MOCK_MESSAGE_ID,
    }
  })
}

/** 可被 AbortSignal 取消的等待 */
function delay(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException('请求已取消', 'AbortError'))
      return
    }
    const timer = window.setTimeout(() => {
      signal?.removeEventListener('abort', handleAbort)
      resolve()
    }, ms)
    const handleAbort = (): void => {
      window.clearTimeout(timer)
      reject(new DOMException('请求已取消', 'AbortError'))
    }
    signal?.addEventListener('abort', handleAbort, { once: true })
  })
}

/** 派发一个事件；返回 true 表示调用方要求停止（shouldStop 命中） */
function emit(options: ChatStreamOptions, event: string, data: unknown): boolean {
  const sseEvent = { event, data: JSON.stringify(data) }
  options.onEvent(sseEvent)
  return options.shouldStop?.(sseEvent) ?? false
}

/** 模拟一次完整的流式问答（与 ssePost 的 onEvent 回调签名一致） */
export async function streamMockChat(payload: ChatStreamPayload, options: ChatStreamOptions): Promise<void> {
  const scenario = currentScenario
  const stages = buildStageEvents(payload, scenario)

  // 生成失败 / 额度用尽：只有 stage，没有 result
  if (scenario === 'sse-error' || scenario === 'quota-error') {
    for (const stage of stages) {
      await delay(STAGE_DELAY_MS, options.signal)
      if (emit(options, 'stage', stage)) return
    }
    await delay(RESULT_DELAY_MS, options.signal)
    const error: ChatErrorPayload =
      scenario === 'quota-error'
        ? {
            msg: '今日大模型额度已用完（1850000/2000000），请联系管理员或明日再试',
            messageId: MOCK_MESSAGE_ID,
            retryable: false,
            code: 429,
          }
        : {
            msg: '字段校验连续失败：字段 dfje 不存在',
            messageId: MOCK_MESSAGE_ID,
            retryable: true,
            code: 400,
          }
    emit(options, 'error', error)
    return
  }

  for (const stage of stages) {
    await delay(STAGE_DELAY_MS, options.signal)
    if (emit(options, 'stage', stage)) return
  }

  await delay(RESULT_DELAY_MS, options.signal)
  const result: ChatResultPayload = {
    sessionId: payload.sessionId ?? MOCK_SESSION_ID,
    message: buildMessage(payload.question, scenario),
  }
  emit(options, 'result', result)
}

/** 模拟 MANUAL 档位手动试跑（契约 §3.2） */
export async function mockVerifyMessage(_id: number): Promise<VerifyResult> {
  await delay(700)
  return {
    execStatus: 'OK',
    rowCount: 20,
    rowCountCapped: false,
    columns: BASE_COLUMNS,
    rows: BASE_ROWS,
    execError: null,
  }
}
