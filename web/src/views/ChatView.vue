<script setup lang="ts">
/**
 * 对话页（M2 核心）：消息流 + SSE 阶段进度 + SQL 卡片 + 数据预览 + 追问
 *
 * 事件协议严格对齐 docs/04 §3.1：
 *   stage  → 更新阶段进度 / sessionId / messageId
 *   result → 渲染 SQL 卡片
 *   error  → 红色错误气泡 + 重试（当前轮不保留旧 SQL）
 *
 * 开发环境可用 VITE_USE_MOCK=true 由 src/mocks/chat.ts 回放 6 种场景；
 * mock 代码通过动态 import 引入，生产构建会被剔除。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  CopyDocument,
  Delete,
  Expand,
  Fold,
  Plus,
  Promotion,
  Refresh,
  RefreshRight,
  VideoPause,
  Warning,
} from '@element-plus/icons-vue'

import { streamChat, submitChatReview, verifyMessage } from '@/api/chat'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import { deleteSession, getSessionMessages, getSessions } from '@/api/session'
import type {
  ChatErrorPayload,
  ChatMessage,
  ChatResultPayload,
  ChatSession,
  ChatStage,
  ChatStagePayload,
  SessionMessage,
  SubmitReviewPayload,
} from '@/api/types'
import DataTable from '@/components/DataTable.vue'
import SqlCodeBlock from '@/components/SqlCodeBlock.vue'
import StageProgress from '@/components/StageProgress.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { ISSUE_TYPE_OPTIONS } from '@/constants/review'
import { useKnowledgeStore } from '@/stores/knowledge'
import type { ChatTurn, ChatTurnStatus } from '@/types/chat-ui'
import { formatElapsed, formatRelativeTime, formatRowCountLabel } from '@/utils/format'
import { STANDARD_QUESTION_TEMPLATE, validateStandardQuestion, type StandardQuestionValidation } from '@/utils/question-format'
import { copyText } from '@/utils/clipboard'
import { isAbortError, type SseEvent } from '@/utils/sse'

/** 空态示例问题（点击填入输入框，不自动发送）
 * 营销库走标准格式（必须带组织编号 + 列清单）；示例库没有 org_no，保留自然语言示例。
 */
const EXAMPLE_QUESTIONS: string[] = [
  '上个月城东供电所的欠费客户清单',
  '上个月各供电所欠费金额汇总',
  '城东供电所专变用户上个月用电量',
]

/** 营销库的标准格式示例（与发送前校验、提示词模板一致） */
const STANDARD_EXAMPLE_QUESTIONS: string[] = [
  '请查询组织编号为 5100150 下所有用户的欠费清单，包括列：供电单位、用户编号、用户名称、欠费年月、欠费值。时间范围：2025年1月-2025年6月',
  '请查询组织编号为 5100102 下所有用户的电费明细，包括列：用户编号、用户名称、账期、应收电费、实收电费',
  '请查询组织编号为 5100120 下所有大工业用户的月度电量，包括列：用户编号、用户名称、账期、结算电量',
]

/**
 * 功能开关：左侧历史会话侧栏（默认显示；M21 只隐藏了顶部导航入口「历史会话」，侧栏保留）
 * 如需再次隐藏侧栏：改 false（隐藏时同时跳过 /api/chat/sessions 请求）
 */
const SHOW_HISTORY_SIDEBAR = true
/**
 * 功能开关：提问模板卡片暂时隐藏（空态三个示例已可点击填入；实现保留，改 true 即可恢复）
 * 注意：发送前硬校验失败时的【复制模板】兜底不受此开关影响。
 */
const SHOW_QUESTION_TEMPLATE = false

const turns = ref<ChatTurn[]>([])
const question = ref('')
const running = ref(false)
/** 当前会话 id：首次提问为空，从第一个 SSE 事件里取，追问时带上；历史侧栏也用它高亮 */
const sessionId = ref<number | null>(null)
const scrollEl = ref<HTMLElement | null>(null)
const kb = useKnowledgeStore()

// ---------------------------------------------------------------------------
// 标准提问（M17）：展示文本模板，用户复制/填入后自己改编号和列；非示例库仍做发送前硬校验
// ---------------------------------------------------------------------------

const questionValidation = ref<StandardQuestionValidation | null>(null)

/** 示例库没有 org_no 字段：保留自然语言提问，不强制标准格式 */
const requireStandardQuestion = computed<boolean>(() => sessionKbId.value !== 1)

/** 当前会话已有成功生成的问答时，后续输入属于多轮追问（后端自动结合上下文补全，不做首轮格式硬校验） */
const isFollowupTurn = computed<boolean>(
  () =>
    sessionId.value !== null &&
    turns.value.some((t) => t.status === 'done' && t.message !== null && t.message.sql !== ''),
)

const composerPlaceholder = computed<string>(() => {
  if (isFollowupTurn.value) {
    return '继续追问微调，例如：加一列用户状态、把销户的去掉、换成组织编号 5100150...'
  }
  return requireStandardQuestion.value
    ? '请按标准格式提问，例如：请查询组织编号为 5100120 下所有用户的欠费清单，包括列：供电单位、用户编号、欠费金额。'
    : '用一句中文描述你要的数据，例如：上个月城东供电所的欠费客户清单'
})

/** 空态示例问题：营销库用标准格式示例，示例库用自然语言示例 */
const exampleQuestions = computed<string[]>(() =>
  requireStandardQuestion.value ? STANDARD_EXAMPLE_QUESTIONS : EXAMPLE_QUESTIONS,
)

function focusComposer(): void {
  void nextTick(() => {
    document.querySelector<HTMLTextAreaElement>('.composer-input textarea')?.focus()
  })
}

/** 复制模板到剪贴板 */
async function copyQuestionTemplate(): Promise<void> {
  const copied = await copyText(STANDARD_QUESTION_TEMPLATE)
  if (copied) {
    ElMessage.success('模板已复制，粘贴后把组织编号和列换成你要的')
  } else {
    ElMessage.error('复制失败，请手动选中复制')
  }
}

/** 直接把模板填进输入框，方便用户改编号/列 */
function fillQuestionTemplate(): void {
  question.value = STANDARD_QUESTION_TEMPLATE
  questionValidation.value = null
  focusComposer()
}

/** 校验失败时的一键入口：复制并填入模板 */
async function applyTemplateFromValidation(): Promise<void> {
  question.value = STANDARD_QUESTION_TEMPLATE
  questionValidation.value = null
  const copied = await copyText(STANDARD_QUESTION_TEMPLATE)
  if (copied) ElMessage.success('模板已复制并填入输入框，修改组织编号和列后发送')
  focusComposer()
}

watch(
  () => [kb.currentKbId, sessionId.value],
  () => {
    questionValidation.value = null
  },
)

// ---------------------------------------------------------------------------
// O9 语义告警 / NULL 占位提示（兼容旧后端：字段缺失或空数组时完全不渲染）
// ---------------------------------------------------------------------------

function normalizeWarningList(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value
    .map((item) => (typeof item === 'string' ? item.trim() : ''))
    .filter((item) => item !== '')
}

/** 系统常规无害提示（如自动外层包装 LIMIT），不作为告警展示 */
function isRoutineWarning(warning: string): boolean {
  return warning.includes('未写 LIMIT') && warning.includes('外层包装 LIMIT')
}

function messageWarnings(message: ChatMessage): string[] {
  return normalizeWarningList(message.warnings).filter((warning) => !isRoutineWarning(warning))
}

function messageNullColumns(message: ChatMessage): string[] {
  return normalizeWarningList(message.nullColumns)
}

/** 若 warnings 未覆盖 nullColumns，补一条 NULL 占位提醒（避免与后端告警重复） */
function nullColumnNotice(message: ChatMessage): string {
  const columns = messageNullColumns(message)
  if (columns.length === 0) return ''
  const warnings = messageWarnings(message)
  const alreadyCovered = warnings.some(
    (warning) => warning.includes('NULL') && columns.every((column) => warning.includes(column)),
  )
  return alreadyCovered ? '' : `以下列未找到对应字段，已用 NULL 占位：${columns.join('、')}`
}

function warningTitle(message: ChatMessage): string {
  const warnings = messageWarnings(message)
  const notice = nullColumnNotice(message)
  if (warnings.length === 0 && notice === '') return ''
  if (warnings.length === 0 && notice !== '') return '部分列无对应字段，已用 NULL 占位'
  return `有 ${warnings.length + (notice !== '' ? 1 : 0)} 项需要留意`
}

// ---------------------------------------------------------------------------
// 历史会话侧栏
// ---------------------------------------------------------------------------

/** 历史会话列表 */
const sessions = ref<ChatSession[]>([])
/** 会话列表范围：默认全部（带库名标签），也可只本库 */
const sessionScope = ref<'all' | 'current'>('all')
const sessionsLoading = ref(false)
const sessionsError = ref('')
/** 切换历史会话时加载消息 */
const historyLoading = ref(false)
/** 侧栏展开状态（窄屏可手动折叠） */
const sidebarOpen = ref<boolean>(window.innerWidth > 900)

// ---------------------------------------------------------------------------
// 会话栏宽度：200~480，默认 260，持久化；拖拽 / 双击复位
// ---------------------------------------------------------------------------

const SIDEBAR_WIDTH_KEY = 'sqlgen.chat.sidebarWidth'
const SIDEBAR_DEFAULT_WIDTH = 260
const SIDEBAR_MIN_WIDTH = 200
const SIDEBAR_MAX_WIDTH = 480

function clampSidebarWidth(value: number): number {
  return Math.min(SIDEBAR_MAX_WIDTH, Math.max(SIDEBAR_MIN_WIDTH, Math.round(value)))
}

function readSidebarWidth(): number {
  try {
    const raw = window.localStorage.getItem(SIDEBAR_WIDTH_KEY)
    const value = raw === null ? Number.NaN : Number(raw)
    if (!Number.isFinite(value)) return SIDEBAR_DEFAULT_WIDTH
    if (value < SIDEBAR_MIN_WIDTH || value > SIDEBAR_MAX_WIDTH) return SIDEBAR_DEFAULT_WIDTH
    return Math.round(value)
  } catch {
    return SIDEBAR_DEFAULT_WIDTH
  }
}

function persistSidebarWidth(): void {
  try {
    window.localStorage.setItem(SIDEBAR_WIDTH_KEY, String(sidebarWidth.value))
  } catch {
    // 忽略存储失败
  }
}

const sidebarWidth = ref<number>(readSidebarWidth())
const sidebarDragging = ref(false)
let sidebarDragStartX = 0
let sidebarDragStartWidth = 0

const sidebarStyle = computed<Record<string, string>>(() => ({
  width: sidebarOpen.value ? `${sidebarWidth.value}px` : '0px',
}))

function startSidebarDrag(event: MouseEvent): void {
  if (!sidebarOpen.value) return
  event.preventDefault()
  sidebarDragging.value = true
  sidebarDragStartX = event.clientX
  sidebarDragStartWidth = sidebarWidth.value
  document.body.style.userSelect = 'none'
  document.addEventListener('mousemove', onSidebarDragMove)
  document.addEventListener('mouseup', stopSidebarDrag)
}

function onSidebarDragMove(event: MouseEvent): void {
  if (!sidebarDragging.value) return
  const nextWidth = clampSidebarWidth(sidebarDragStartWidth + event.clientX - sidebarDragStartX)
  sidebarWidth.value = nextWidth
}

function stopSidebarDrag(): void {
  if (!sidebarDragging.value) return
  sidebarDragging.value = false
  document.body.style.userSelect = ''
  document.removeEventListener('mousemove', onSidebarDragMove)
  document.removeEventListener('mouseup', stopSidebarDrag)
  persistSidebarWidth()
}

function resetSidebarWidth(): void {
  sidebarWidth.value = SIDEBAR_DEFAULT_WIDTH
  persistSidebarWidth()
}

function toggleSidebar(): void {
  sidebarOpen.value = !sidebarOpen.value
}
/** mock 模式不请求历史接口（mock 只回放问答流） */
const historyEnabled: boolean = !(import.meta.env.DEV && import.meta.env.VITE_USE_MOCK === 'true')

let turnSeq = 0
let abortController: AbortController | null = null
let elapsedTimer: ReturnType<typeof setInterval> | undefined

const canSend = computed<boolean>(() => !running.value && question.value.trim() !== '')

/** 当前会话绑定的知识库（无会话时显示顶部选中的库） */
const sessionKbId = computed<number>(() => kb.sessionLock?.kbId ?? kb.currentKbId)

/** 历史会话：默认全部，切换「本库」时按当前知识库过滤（不会因管理端切库而清空） */
const visibleSessions = computed<ChatSession[]>(() => {
  if (sessionScope.value === 'all') return sessions.value
  return sessions.value.filter((session) => session.knowledgeBaseId === kb.currentKbId)
})

async function loadSessions(): Promise<void> {
  // 侧栏隐藏时不再请求历史会话（避免无意义 /api/chat/sessions 请求）
  if (!SHOW_HISTORY_SIDEBAR) return
  if (!historyEnabled) {
    sessionsError.value = 'MOCK 模式不加载历史会话'
    return
  }
  sessionsLoading.value = true
  sessionsError.value = ''
  try {
    // M13 起会话列表按 dsId 过滤；这里逐个知识库查询再合并，默认显示全部会话
    await kb.load()
    const kbIds = kb.list.length > 0 ? kb.list.map((item) => item.id) : [undefined]
    const results = await Promise.all(kbIds.map((id) => getSessions(1, 50, id).catch(() => null)))
    const merged = new Map<number, ChatSession>()
    for (const result of results) {
      if (result === null) continue
      for (const session of result.list) merged.set(session.id, session)
    }
    sessions.value = [...merged.values()].sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : -1))
  } catch (error) {
    sessionsError.value = isApiNotFound(error) ? '历史会话接口开发中' : toErrorMessage(error, '加载历史会话失败')
  } finally {
    sessionsLoading.value = false
  }
}

/** 把后端消息（USER / ASSISTANT 混排）还原成页面的问答轮次 */
function buildTurnsFromMessages(messages: SessionMessage[]): ChatTurn[] {
  const restored: ChatTurn[] = []
  let pendingUserQuestion: string | null = null

  for (const message of messages) {
    if (message.role === 'USER') {
      pendingUserQuestion = message.question
      continue
    }
    const base: ChatTurn = {
      id: ++turnSeq,
      question: pendingUserQuestion !== null ? pendingUserQuestion : message.question,
      status: 'done',
      sessionId: sessionId.value,
      messageId: message.id,
      message: message as ChatMessage,
      errorMessage: '',
      errorCode: null,
      retryable: true,
      stages: [],
      elapsedMs: message.elapsedMs,
      startedAt: 0,
      verifying: false,
    }
    restored.push(base)
    pendingUserQuestion = null
  }

  // 有提问但没有助手消息（历史里失败/中断的轮次）
  if (pendingUserQuestion !== null) {
    restored.push({
      id: ++turnSeq,
      question: pendingUserQuestion,
      status: 'failed',
      sessionId: sessionId.value,
      messageId: null,
      message: null,
      errorMessage: '历史记录中该问题没有生成结果',
      errorCode: null,
      retryable: false,
      stages: [],
      elapsedMs: 0,
      startedAt: 0,
      verifying: false,
    })
  }
  return restored
}

/** 切换历史会话：拉取消息并还原消息流 */
async function switchSession(session: ChatSession): Promise<void> {
  const id = session.id
  if (running.value) abortController?.abort()
  const sessionKbId = session.knowledgeBaseId ?? kb.currentKbId
  kb.setCurrentKbId(sessionKbId)
  kb.lockSession(id, sessionKbId)
  if (sessionId.value === id && turns.value.length > 0) return
  sessionId.value = id
  turns.value = []
  historyLoading.value = true
  try {
    const result = await getSessionMessages(id)
    turnSeq = 0
    turns.value = buildTurnsFromMessages(result.list)
    await scrollToBottom()
  } catch (error) {
    if (isApiNotFound(error)) {
      sessionsError.value = '历史会话接口开发中'
    } else {
      ElMessage.error(toErrorMessage(error, '加载会话消息失败'))
    }
  } finally {
    historyLoading.value = false
  }
}

/** 新建会话：清空当前消息流 */
function newChat(): void {
  abortController?.abort()
  turns.value = []
  question.value = ''
  sessionId.value = null
  kb.unlockSession()
  historyLoading.value = false
  void nextTick(() => scrollToBottom())
}

/** 删除会话 */
async function removeSession(session: ChatSession): Promise<void> {
  try {
    await ElMessageBox.confirm(`确定删除会话「${session.title}」吗？删除后不可恢复。`, '删除会话', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await deleteSession(session.id)
    ElMessage.success('会话已删除')
    if (sessionId.value === session.id) newChat()
    await loadSessions()
  } catch (error) {
    if (isApiNotFound(error)) {
      ElMessage.info('历史会话接口开发中')
    } else {
      ElMessage.error(toErrorMessage(error, '删除会话失败'))
    }
  }
}

// ---------------------------------------------------------------------------
// 开发 mock 场景切换（仅 DEV + VITE_USE_MOCK=true 生效）
// ---------------------------------------------------------------------------

interface MockScenarioItem {
  value: string
  label: string
}

const mockEnabled: boolean = import.meta.env.DEV && import.meta.env.VITE_USE_MOCK === 'true'
const mockScenarios = ref<MockScenarioItem[]>([])
const mockScenario = ref<string>('ok')

function onMockScenarioChange(value: string | number | boolean | undefined): void {
  // 内联条件：生产构建时 DEV=false，整个分支（含 dynamic import）被静态剔除
  if (!(import.meta.env.DEV && import.meta.env.VITE_USE_MOCK === 'true')) return
  const selected = String(value ?? '')
  void import('@/mocks/chat').then((mock) => {
    mock.setMockScenario(selected)
    const label = mockScenarios.value.find((item) => item.value === selected)?.label ?? selected
    ElMessage.info(`已切换 mock 场景：${label}，请重新提问或点击卡片上的「重新生成」`)
  })
}

// ---------------------------------------------------------------------------
// 发送 / 流式接收
// ---------------------------------------------------------------------------

async function send(): Promise<void> {
  const text = question.value.trim()
  if (text === '' || running.value) return
  // 非示例库首轮提问：必须符合「组织编号 + 列清单」标准格式；多轮追问放行交由后端 Query Rewrite 补全
  if (requireStandardQuestion.value && !isFollowupTurn.value) {
    const result = validateStandardQuestion(text)
    questionValidation.value = result
    if (!result.valid) {
      ElMessage.warning(result.errors[0] ?? '请按标准格式提问')
      return
    }
  }
  questionValidation.value = null
  question.value = ''

  const turn = reactive<ChatTurn>({
    id: ++turnSeq,
    question: text,
    status: 'generating',
    sessionId: sessionId.value,
    messageId: null,
    message: null,
    errorMessage: '',
    errorCode: null,
    retryable: true,
    stages: [],
    elapsedMs: 0,
    startedAt: 0,
    verifying: false,
  })
  turns.value.push(turn)
  await scrollToBottom()
  await executeTurn(turn)
}

async function executeTurn(turn: ChatTurn): Promise<void> {
  running.value = true
  turn.status = 'generating'
  turn.message = null
  turn.messageId = null
  turn.errorMessage = ''
  turn.errorCode = null
  turn.retryable = true
  turn.stages = []
  turn.elapsedMs = 0
  turn.startedAt = performance.now()

  abortController = new AbortController()
  startElapsedTimer(turn)

  try {
    await streamChat(
      {
        sessionId: sessionId.value,
        // 首次提问指定知识库；追问带上 sessionId 后不再传，避免换库 400
        knowledgeBaseId: sessionId.value === null ? kb.currentKbId : undefined,
        question: turn.question,
      },
      {
        signal: abortController.signal,
        onEvent: (event) => handleSseEvent(event, turn),
        // 契约要求：收到终态事件立即断开，释放后端连接
        shouldStop: (event) => event.event === 'result' || event.event === 'error',
      },
    )
    if (turn.status === 'generating') {
      // 流结束但没有 result / error：按失败处理，避免界面一直转圈
      turn.status = 'failed'
      turn.errorMessage = '连接已结束，但未收到结果事件，请重试'
      turn.retryable = true
    }
  } catch (error) {
    if (isAbortError(error)) {
      turn.status = 'stopped'
      turn.errorMessage = '已停止生成'
    } else {
      turn.status = 'failed'
      turn.errorMessage = error instanceof Error ? error.message : '请求失败，请重试'
      turn.retryable = true
    }
  } finally {
    stopElapsedTimer()
    // onEvent 回调里可能已把状态改成 done，TS 控制流分析看不到，用函数判断避免误报
    if (!isTurnDone(turn.status)) turn.elapsedMs = performance.now() - turn.startedAt
    running.value = false
    abortController = null
    await scrollToBottom()
    // 生成完成后刷新历史侧栏（新建会话出现在列表里 / 消息数更新）
    if (SHOW_HISTORY_SIDEBAR && historyEnabled) await loadSessions()
  }
}

function handleSseEvent(event: SseEvent, turn: ChatTurn): void {
  try {
    switch (event.event) {
      case 'stage': {
        const payload = JSON.parse(event.data) as ChatStagePayload
        // sessionId 只在第一个事件给出，后续事件可能没有
        if (typeof payload.sessionId === 'number') {
          sessionId.value = payload.sessionId
          turn.sessionId = payload.sessionId
        }
        if (typeof payload.messageId === 'number') turn.messageId = payload.messageId
        // 阶段数量不固定（OFF/MANUAL 没有 VERIFYING），按收到的事件动态累加
        if (isKnownStage(payload.stage) && turn.stages[turn.stages.length - 1] !== payload.stage) {
          turn.stages.push(payload.stage)
        }
        return
      }
      case 'result': {
        const payload = JSON.parse(event.data) as ChatResultPayload
        sessionId.value = payload.sessionId
        turn.sessionId = payload.sessionId
        turn.messageId = payload.message.id
        // 会话建立后锁定知识库，追问不能换库
        kb.lockSession(payload.sessionId, payload.message.knowledgeBaseId ?? kb.currentKbId)
        turn.message = payload.message
        turn.status = 'done'
        turn.elapsedMs = payload.message.elapsedMs
        return
      }
      case 'error': {
        const payload = JSON.parse(event.data) as ChatErrorPayload
        if (typeof payload.messageId === 'number') turn.messageId = payload.messageId
        turn.status = 'failed'
        turn.errorMessage = payload.msg !== '' ? payload.msg : '生成失败，请重试'
        turn.errorCode = typeof payload.code === 'number' ? payload.code : null
        // 遵循后端 retryable：429 当日额度用尽时为 false，并发繁忙时为 true
        turn.retryable = typeof payload.retryable === 'boolean' ? payload.retryable : payload.code !== 429
        turn.elapsedMs = performance.now() - turn.startedAt
        return
      }
      default:
        // 未知事件忽略（兼容后端后续新增事件类型）
        return
    }
  } catch (error) {
    // JSON 解析失败属于服务端数据异常：中断本次流，按失败处理
    if (error instanceof SyntaxError) {
      throw new Error('服务端返回的事件数据无法解析，请重试')
    }
    throw error
  }
}

function isKnownStage(stage: ChatStage): stage is 'RECALL' | 'GENERATING' | 'VALIDATING' | 'VERIFYING' {
  return stage === 'RECALL' || stage === 'GENERATING' || stage === 'VALIDATING' || stage === 'VERIFYING'
}

/** 是否已成功完成（独立函数：避免 TS 对异步回调里的状态变更收窄后误报比较错误） */
function isTurnDone(status: ChatTurnStatus): boolean {
  return status === 'done'
}

function startElapsedTimer(turn: ChatTurn): void {
  stopElapsedTimer()
  elapsedTimer = setInterval(() => {
    turn.elapsedMs = performance.now() - turn.startedAt
  }, 200)
}

function stopElapsedTimer(): void {
  if (elapsedTimer !== undefined) {
    clearInterval(elapsedTimer)
    elapsedTimer = undefined
  }
}

/** 用户点「停止」：AbortController 中断 SSE，ssePost 内部会 reader.cancel */
function stopGeneration(): void {
  abortController?.abort()
}

/** 失败后「重试」：复用同一轮问题，不新增用户气泡 */
async function retryTurn(turn: ChatTurn): Promise<void> {
  if (running.value) return
  await executeTurn(turn)
}

/** MANUAL 档位手动验证（契约 §3.2）；SKIPPED 档位不显示此按钮 */
async function handleVerify(turn: ChatTurn): Promise<void> {
  if (turn.message === null || turn.verifying) return
  turn.verifying = true
  try {
    const result = await verifyMessage(turn.message.id)
    turn.message = {
      ...turn.message,
      execStatus: result.execStatus,
      rowCount: result.rowCount,
      // 旧后端可能不返回 rowCountCapped，沿用原值
      rowCountCapped: result.rowCountCapped ?? turn.message.rowCountCapped,
      columns: result.columns,
      rows: result.rows,
      execError: result.execError,
    }
    if (result.execStatus === 'OK') {
      ElMessage.success('验证成功，已刷新数据预览')
    } else if (result.execStatus === 'SCHEMA_OK') {
      ElMessage.success('结构校验通过')
    } else {
      ElMessage.warning(result.execError ?? '校验未通过，请核对 SQL')
    }
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '验证失败，请稍后重试')
  } finally {
    turn.verifying = false
  }
}

function useExample(text: string): void {
  question.value = text
}

// ---------------------------------------------------------------------------
// 标记待优化（问题审查闭环）
// ---------------------------------------------------------------------------

type ReviewButtonType = 'warning' | 'success'

interface ReviewButtonMeta {
  text: string
  type: ReviewButtonType
}

function reviewButtonMeta(message: ChatMessage): ReviewButtonMeta {
  if (message.reviewStatus === 'PENDING') return { text: '已标记待审查', type: 'warning' }
  if (message.reviewStatus === 'RESOLVED') return { text: '已处理优化', type: 'success' }
  return { text: '标记待优化', type: 'warning' }
}

/** 复制问答 ID（纯数字），便于用户发给管理员排查 */
async function copyMessageId(id: number): Promise<void> {
  if (!Number.isFinite(id) || id <= 0) return
  const copied = await copyText(String(id))
  if (copied) ElMessage.success(`已复制问答 ID #${id}`)
  else ElMessage.error('复制失败，请手动选中复制')
}

const reviewDialog = reactive({
  visible: false,
  saving: false,
  turnId: 0,
  messageId: 0,
  question: '',
  issueTypes: [] as string[],
  userNote: '',
  noteError: '',
})

function openReviewDialog(turn: ChatTurn): void {
  if (turn.message === null) return
  reviewDialog.turnId = turn.id
  reviewDialog.messageId = turn.message.id
  reviewDialog.question = turn.question !== '' ? turn.question : turn.message.question
  const issueTypes = turn.message.reviewIssueTypes
  reviewDialog.issueTypes = Array.isArray(issueTypes) ? [...issueTypes] : []
  reviewDialog.userNote = turn.message.reviewNote ?? ''
  reviewDialog.noteError = ''
  reviewDialog.visible = true
}

async function submitReview(): Promise<void> {
  const note = reviewDialog.userNote.trim()
  if (note === '') {
    reviewDialog.noteError = '请填写具体错在哪里，不能留空'
    ElMessage.warning('请填写具体错在哪里，不能留空')
    return
  }
  if (reviewDialog.messageId <= 0) return
  reviewDialog.saving = true
  try {
    const payload: SubmitReviewPayload = { userNote: note }
    if (reviewDialog.issueTypes.length > 0) payload.issueTypes = [...reviewDialog.issueTypes]
    const result = await submitChatReview(reviewDialog.messageId, payload)
    const turn = turns.value.find((item) => item.id === reviewDialog.turnId)
    if (turn !== undefined && turn.message !== null) {
      turn.message.reviewStatus = 'PENDING'
      turn.message.reviewNote = result.userNote !== '' ? result.userNote : note
      turn.message.reviewIssueTypes = Array.isArray(result.issueTypes)
        ? [...result.issueTypes]
        : [...reviewDialog.issueTypes]
    }
    reviewDialog.visible = false
    reviewDialog.noteError = ''
    ElMessage.success('已标记待优化，管理员将在后台审查处理')
  } catch (error) {
    ElMessage.error(toErrorMessage(error, '标记待优化失败'))
  } finally {
    reviewDialog.saving = false
  }
}

async function scrollToBottom(): Promise<void> {
  await nextTick()
  const el = scrollEl.value
  if (el !== null) {
    el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }
}

// 键盘：Enter 直接发送，Ctrl / Cmd + Enter（以及 Shift + Enter）换行；输入法组词态不触发发送
function onComposerKeydown(event: Event | KeyboardEvent): void {
  if (!(event instanceof KeyboardEvent)) return
  if (event.isComposing || event.keyCode === 229) return
  if (event.key !== 'Enter') return

  if (event.ctrlKey || event.metaKey) {
    event.preventDefault()
    const target = event.target instanceof HTMLTextAreaElement ? event.target : null
    if (target === null) {
      if (question.value.length < 500) question.value += '\n'
      return
    }
    const start = target.selectionStart ?? question.value.length
    const end = target.selectionEnd ?? start
    const next = question.value.slice(0, start) + '\n' + question.value.slice(end)
    if (next.length > 500) return
    question.value = next
    const caret = start + 1
    void nextTick(() => {
      target.selectionStart = caret
      target.selectionEnd = caret
    })
    return
  }

  if (event.shiftKey) return

  event.preventDefault()
  void send()
}

onMounted(async () => {
  void kb.load()
  if (SHOW_HISTORY_SIDEBAR) void loadSessions()
  // 内联条件：生产构建时 DEV=false，整个分支（含 dynamic import）被静态剔除
  if (!(import.meta.env.DEV && import.meta.env.VITE_USE_MOCK === 'true')) return
  const mock = await import('@/mocks/chat')
  mockScenarios.value = mock.MOCK_SCENARIOS.map((item) => ({ value: item.value, label: item.label }))
  mockScenario.value = mock.getMockScenario()
})

onBeforeUnmount(() => {
  abortController?.abort()
  stopElapsedTimer()
  // 离开对话页解除会话知识库锁，管理端可自由切换知识库
  kb.unlockSession()
  document.removeEventListener('mousemove', onSidebarDragMove)
  document.removeEventListener('mouseup', stopSidebarDrag)
  document.body.style.userSelect = ''
})
</script>

<template>
  <div class="chat-page" :class="{ 'is-resizing': sidebarDragging }">
    <!-- 历史会话侧栏（窄屏可折叠） -->
    <aside v-if="SHOW_HISTORY_SIDEBAR" class="chat-sidebar" :class="{ 'is-collapsed': !sidebarOpen }" :style="sidebarStyle">
      <div class="sidebar-head">
        <el-button type="primary" class="new-chat-btn" :icon="Plus" @click="newChat">新建会话</el-button>
        <el-button link :icon="Refresh" :loading="sessionsLoading" title="刷新会话列表" @click="loadSessions" />
      </div>

      <div class="session-scope">
        <el-radio-group v-model="sessionScope" size="small">
          <el-radio-button value="all">全部会话</el-radio-button>
          <el-radio-button value="current">仅本系统</el-radio-button>
        </el-radio-group>
        <span class="scope-hint">{{ kb.kbName(kb.currentKbId) }}</span>
      </div>

      <div v-loading="sessionsLoading" class="session-list">
        <button
          v-for="session in visibleSessions"
          :key="session.id"
          type="button"
          class="session-item"
          :class="{ 'is-active': sessionId === session.id }"
          @click="switchSession(session)"
        >
          <span class="session-title" :title="session.title !== '' ? session.title : '未命名会话'">
            {{ session.title !== '' ? session.title : '未命名会话' }}
          </span>
          <span class="session-meta">
            <span>{{ formatRelativeTime(session.updatedAt) }}</span>
            <span>{{ session.messageCount }} 条消息</span>
            <span class="session-kb">{{ kb.kbName(session.knowledgeBaseId) }}</span>
          </span>
          <el-icon class="session-delete" title="删除会话" @click.stop="removeSession(session)">
            <Delete />
          </el-icon>
        </button>

        <el-empty
          v-if="!sessionsLoading && visibleSessions.length === 0 && sessionsError === ''"
          :description="sessionScope === 'all' ? '还没有提过问题' : `当前业务系统（${kb.kbName(kb.currentKbId)}）还没有会话`"
          :image-size="56"
          class="session-empty"
        />
        <p v-if="sessionsError !== ''" class="session-error">{{ sessionsError }}</p>
      </div>

      <div class="sidebar-foot">
        <span class="sidebar-foot-hint">{{ historyEnabled ? `共 ${visibleSessions.length} 个会话` : 'MOCK 模式' }}</span>
      </div>
    </aside>

    <!-- 会话栏拖拽条：6px，双击恢复默认宽度 -->
    <div
      v-if="SHOW_HISTORY_SIDEBAR && sidebarOpen"
      class="sidebar-resizer"
      :class="{ 'is-active': sidebarDragging }"
      title="拖动调整宽度，双击恢复默认"
      @mousedown="startSidebarDrag"
      @dblclick="resetSidebarWidth"
    />

    <!-- 主对话区 -->
    <div class="chat-main">
      <header class="chat-header">
        <div class="header-left">
          <el-button
            v-if="SHOW_HISTORY_SIDEBAR"
            link
            class="sidebar-toggle"
            :icon="sidebarOpen ? Fold : Expand"
            :title="sidebarOpen ? '收起历史会话' : '展开历史会话'"
            @click="toggleSidebar"
          />
          <div>
            <h2 class="page-title">智能问答</h2>
            <p class="page-subtitle">用一句中文描述你要的数据，系统生成 SQL 并校验表结构合法性；复制到查询工具执行前请核对。</p>
          </div>
        </div>
        <div class="header-kb">
          <!-- 侧栏隐藏时才需要这个入口（侧栏显示时用侧栏里的【新建会话】） -->
          <el-button v-if="!SHOW_HISTORY_SIDEBAR" size="small" :icon="Plus" @click="newChat">新建会话</el-button>
          <el-tag size="small" type="info" effect="plain">业务系统：{{ kb.kbName(sessionKbId) }}</el-tag>
          <el-tooltip
            v-if="kb.sessionLock !== null"
            content="当前会话已绑定业务系统，追问不能换系统；需要换系统请先新建会话"
            placement="bottom-end"
          >
            <el-tag size="small" type="warning" effect="plain">已锁定</el-tag>
          </el-tooltip>
        </div>
        <el-tag v-if="mockEnabled" type="warning" effect="dark" size="small">MOCK 模式</el-tag>
      </header>

      <div ref="scrollEl" v-loading="historyLoading" class="chat-scroll">
      <div class="chat-inner">
        <!-- 空态：示例问题 -->
        <div v-if="turns.length === 0" class="chat-empty">
          <div class="empty-title">用一句中文描述你要的数据</div>
          <p class="empty-desc">不用懂表名和字段名，系统会自动匹配表结构、生成 SQL 并校验字段合法性。</p>
          <div v-if="requireStandardQuestion" class="empty-format-guide">
            <span class="format-guide-text">
              首次提问请写明<strong>组织编号</strong>（可去顶部「组织速查」查询）和<strong>包括列：...</strong>（至少 2 列）；生成后可直接追问微调，无需重复格式。
            </span>
            <el-button link type="primary" size="small" @click="fillQuestionTemplate">填入标准模板</el-button>
          </div>
          <div class="example-list">
            <button
              v-for="example in exampleQuestions"
              :key="example"
              type="button"
              class="example-chip"
              @click="useExample(example)"
            >
              {{ example }}
            </button>
          </div>
        </div>

        <div v-for="turn in turns" :key="turn.id" class="chat-turn">
          <!-- 用户问题 -->
          <div class="user-row">
            <div class="user-bubble">{{ turn.question }}</div>
          </div>

          <!-- 助手回复 -->
          <div class="assistant-row">
            <div class="assistant-avatar">SQL</div>
            <div class="assistant-body">
              <!-- 生成中：阶段进度（按收到的 stage 事件动态累加，可能是 3 或 4 个） -->
              <div v-if="turn.status === 'generating'" class="pending-card">
                <StageProgress :stages="turn.stages" :elapsed-ms="turn.elapsedMs" :failed="false" />
                <p class="pending-hint">正在生成，一般需要 8~20 秒，请稍候…</p>
              </div>

              <!-- 成功：SQL 卡片 -->
              <article v-else-if="turn.status === 'done' && turn.message !== null" class="assistant-card">
                <header class="card-header">
                  <StatusBadge :exec-status="turn.message.execStatus" :confidence="turn.message.confidence" />
                  <span v-if="turn.message.rowCount !== null" class="card-meta">
                    返回 {{ formatRowCountLabel(turn.message.rowCount, turn.message.rowCountCapped) }}
                  </span>
                  <span class="card-meta">耗时 {{ formatElapsed(turn.message.elapsedMs) }}</span>
                  <span v-if="turn.message.repairRounds > 0" class="card-meta">
                    自动修复 {{ turn.message.repairRounds }} 轮
                  </span>
                </header>

                <!-- O9：语义告警 / NULL 占位提醒；无 warnings/nullColumns 时完全不渲染 -->
                <el-alert
                  v-if="warningTitle(turn.message) !== ''"
                  class="turn-warning-alert"
                  type="warning"
                  :closable="false"
                  :title="warningTitle(turn.message)"
                  show-icon
                >
                  <ul class="turn-warning-list">
                    <li v-for="(warning, warningIdx) in messageWarnings(turn.message)" :key="`warning-${warningIdx}`">
                      {{ warning }}
                    </li>
                    <li v-if="nullColumnNotice(turn.message) !== ''">{{ nullColumnNotice(turn.message) }}</li>
                  </ul>
                </el-alert>

                <!-- 复制/下载只使用 message.sql 原文，不拼接外层 LIMIT -->
                <SqlCodeBlock :sql="turn.message.sql" :sql-pretty="turn.message.sqlPretty" :question="turn.question" />

                <section class="insight">
                  <h4 class="insight-title">我是怎么理解的</h4>
                  <p class="insight-text">{{ turn.message.explain !== '' ? turn.message.explain : '—' }}</p>
                  <div v-if="turn.message.assumptions.length > 0" class="insight-row">
                    <span class="insight-label">假设</span>
                    <ul class="assumption-list">
                      <li v-for="(assumption, idx) in turn.message.assumptions" :key="idx">{{ assumption }}</li>
                    </ul>
                  </div>
                  <div v-if="turn.message.tables.length > 0" class="insight-row">
                    <span class="insight-label">用到的表</span>
                    <div class="table-tag-list">
                      <el-tag
                        v-for="tableName in turn.message.tables"
                        :key="tableName"
                        size="small"
                        effect="plain"
                        class="table-tag mono"
                        :title="tableName"
                      >
                        <template v-if="tableName.includes('.')">
                          <span class="table-tag-schema">{{ tableName.slice(0, tableName.indexOf('.') + 1) }}</span><span>{{ tableName.slice(tableName.indexOf('.') + 1) }}</span>
                        </template>
                        <template v-else>{{ tableName }}</template>
                      </el-tag>
                    </div>
                  </div>
                </section>

                <!-- 数据预览（OK） -->
                <section v-if="turn.message.execStatus === 'OK'" class="preview-section">
                  <header class="preview-header">
                    <span class="preview-title">数据预览</span>
                    <span class="preview-meta">{{ formatRowCountLabel(turn.message.rowCount, turn.message.rowCountCapped) }}</span>
                  </header>
                  <DataTable
                    :columns="turn.message.columns"
                    :rows="turn.message.rows"
                    :row-count="turn.message.rowCount"
                    :row-count-capped="turn.message.rowCountCapped"
                  />
                </section>

                <!-- 结构已校验（SCHEMA_OK）：只 EXPLAIN，无数据、无行数 -->
                <div v-else-if="turn.message.execStatus === 'SCHEMA_OK'" class="schema-hint">
                  <el-tag type="primary" size="small" effect="plain">结构已校验</el-tag>
                  <span>仅校验表字段是否存在，未验证数据正确性；当前知识库不返回数据预览。</span>
                </div>

                <!-- 执行报错（ERROR）：展示 MySQL 错误 -->
                <el-alert
                  v-else-if="turn.message.execStatus === 'ERROR'"
                  class="exec-error"
                  type="warning"
                  show-icon
                  :closable="false"
                  title="SQL 校验失败"
                >
                  <template #default>
                    <p class="exec-error-text">
                      {{ turn.message.execError !== null && turn.message.execError !== '' ? turn.message.execError : '执行报错，请补充条件后重试' }}
                    </p>
                  </template>
                </el-alert>

                <!-- 未验证（SKIPPED，OFF 档位 / 业务库连不上 / 连接中断）：禁止调用 verify 接口 -->
                <div v-else-if="turn.message.execStatus === 'SKIPPED'" class="skipped-hint">
                  <div class="skipped-line">
                    <el-tag type="info" size="small" effect="plain">未验证</el-tag>
                    <span>本 SQL 未经校验；复制到 Navicat 执行前请自行核对。</span>
                  </div>
                  <p v-if="turn.message.execError !== null && turn.message.execError !== ''" class="skipped-reason">
                    原因：{{ turn.message.execError }}
                  </p>
                </div>

                <!-- 待验证（UNVERIFIED，仅 MANUAL 档位）：手动验证 -->
                <div v-else-if="turn.message.execStatus === 'UNVERIFIED'" class="unverified-row">
                  <span class="unverified-text">当前校验档位为 MANUAL，可点击手动验证。</span>
                  <el-button type="primary" size="small" :loading="turn.verifying" @click="handleVerify(turn)">
                    验证一下
                  </el-button>
                </div>

                <!-- 校验未完成（execStatus 为空，如中途切页/连接中断）：绝不误显 MANUAL 试跑按钮 -->
                <div v-else class="skipped-hint">
                  <div class="skipped-line">
                    <el-tag type="info" size="small" effect="plain">未完成校验</el-tag>
                    <span>本次问答未完成结构校验（可能因页面切换或连接中断），复制到 Navicat 执行前请自行核对，或点击「重新生成」。</span>
                  </div>
                </div>

                <footer class="card-footer">
                  <div class="footer-meta">
                    <el-tooltip content="点击复制问答 ID，便于管理员排查" placement="top">
                      <button
                        type="button"
                        class="message-id-badge mono"
                        @click="copyMessageId(turn.message.id)"
                      >
                        问答 ID #{{ turn.message.id }}
                      </button>
                    </el-tooltip>
                    <span class="footer-note">生成于 {{ turn.message.createdAt }}</span>
                  </div>
                  <div class="footer-actions">
                    <el-button
                      link
                      size="small"
                      :type="reviewButtonMeta(turn.message).type"
                      :icon="Warning"
                      :disabled="running"
                      @click="openReviewDialog(turn)"
                    >
                      {{ reviewButtonMeta(turn.message).text }}
                    </el-button>
                    <el-button link size="small" :icon="RefreshRight" :disabled="running" @click="retryTurn(turn)">
                      重新生成
                    </el-button>
                  </div>
                </footer>
              </article>

              <!-- 失败 / 停止：错误气泡（当前轮不保留旧 SQL） -->
              <div v-else class="error-bubble">
                <el-alert
                  :type="turn.status === 'stopped' ? 'info' : 'error'"
                  show-icon
                  :closable="false"
                  :title="turn.status === 'stopped' ? '已停止生成' : '生成失败'"
                >
                  <template #default>
                    <p class="error-text">{{ turn.errorMessage }}</p>
                  </template>
                </el-alert>
                <div class="error-actions">
                  <el-button
                    v-if="turn.retryable"
                    size="small"
                    type="primary"
                    plain
                    :icon="RefreshRight"
                    :disabled="running"
                    @click="retryTurn(turn)"
                  >
                    重试
                  </el-button>
                  <span v-if="turn.errorCode === 429 && !turn.retryable" class="quota-hint">今日额度已用完，请联系管理员，明日再试。</span>
                  <span v-else-if="turn.errorCode === 429" class="quota-hint">当前使用人数较多，请稍候点击「重试」。</span>
                  <span v-else class="error-hint">如果连续失败，可以补充表名、时间范围，或换个说法</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 输入区 -->
    <div class="chat-composer">
      <!-- 提问模板（M17）：复制/填入后自行修改编号和列；M21 暂时隐藏 -->
      <div v-if="SHOW_QUESTION_TEMPLATE" class="question-template">
        <div class="template-head">
          <span class="template-title">提问模板</span>
          <span class="template-tip">
            {{ requireStandardQuestion ? '复制后改成你的组织编号和列；组织编号可在「组织速查」查' : '示例库可不按该格式，直接自然语言提问即可' }}
          </span>
          <div class="template-actions">
            <el-button size="small" :icon="CopyDocument" @click="copyQuestionTemplate">复制模板</el-button>
            <el-button size="small" type="primary" plain @click="fillQuestionTemplate">填入输入框</el-button>
          </div>
        </div>
        <div class="template-text">{{ STANDARD_QUESTION_TEMPLATE }}</div>
      </div>

      <div class="composer-box">
        <el-input
          v-model="question"
          type="textarea"
          :rows="2"
          resize="none"
          maxlength="500"
          show-word-limit
          class="composer-input"
          :placeholder="composerPlaceholder"
          @keydown="onComposerKeydown"
        />
        <div class="composer-actions">
          <span class="composer-hint">Enter 发送，Ctrl + Enter 换行</span>
          <el-button
            v-if="requireStandardQuestion && !isFollowupTurn && !running"
            link
            type="primary"
            size="small"
            class="composer-template-btn"
            @click="fillQuestionTemplate"
          >
            填入标准模板
          </el-button>
          <el-button v-if="running" :icon="VideoPause" @click="stopGeneration">停止</el-button>
          <el-button v-else type="primary" :icon="Promotion" :disabled="!canSend" @click="send">发送</el-button>
        </div>

        <div v-if="questionValidation !== null && !questionValidation.valid" class="question-validation">
          <span v-for="(message, index) in questionValidation.errors" :key="index" class="validation-item">
            ● {{ message }}
          </span>
          <el-button link type="primary" size="small" @click="applyTemplateFromValidation">复制模板</el-button>
        </div>

        <!-- 开发 mock 场景切换（生产构建不包含） -->
        <div v-if="mockEnabled" class="mock-bar">
          <el-tag type="warning" size="small" effect="plain">MOCK</el-tag>
          <span class="mock-label">场景</span>
          <el-radio-group v-model="mockScenario" size="small" @change="onMockScenarioChange">
            <el-radio-button v-for="item in mockScenarios" :key="item.value" :value="item.value">
              {{ item.label }}
            </el-radio-button>
          </el-radio-group>
          <span class="mock-hint">仅开发环境生效，切换后重新提问</span>
        </div>
      </div>
    </div>
    </div>

    <!-- 标记待优化 -->
    <el-dialog v-model="reviewDialog.visible" title="标记待优化" width="560px" :close-on-click-modal="false">
      <div class="review-question">
        <div class="review-question-head">
          <span class="review-question-label">原问题</span>
          <span class="review-question-id mono">问答 ID #{{ reviewDialog.messageId }}</span>
        </div>
        <div class="review-question-text">{{ reviewDialog.question }}</div>
      </div>
      <el-form label-position="top">
        <el-form-item label="问题类型">
          <el-checkbox-group v-model="reviewDialog.issueTypes" class="review-issue-group">
            <el-checkbox v-for="issueType in ISSUE_TYPE_OPTIONS" :key="issueType" :value="issueType" border size="small">
              {{ issueType }}
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item label="错在哪里" required :error="reviewDialog.noteError">
          <el-input
            v-model="reviewDialog.userNote"
            type="textarea"
            :rows="4"
            maxlength="2000"
            show-word-limit
            placeholder="例如：漏了过滤条件、用错表/字段、缺少某个枚举值或业务口径不对"
            @input="reviewDialog.noteError = ''"
          />
          <div class="review-note-hint">
            必填：请写清哪里错了，例如漏了过滤条件、用错表/字段、缺少某个枚举值或业务口径不对
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="reviewDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="reviewDialog.saving" @click="submitReview">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.chat-page {
  display: flex;
  height: 100%;
  min-height: 0;
}

/* ---------- 历史会话侧栏 ---------- */
.chat-sidebar {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  background: var(--sqlgen-panel);
  border-right: 1px solid var(--sqlgen-border);
  transition: width 0.2s ease;
}

.chat-sidebar.is-collapsed {
  width: 0 !important;
  border-right: none;
}

.chat-page.is-resizing .chat-sidebar {
  transition: none;
}

.sidebar-resizer {
  flex: 0 0 6px;
  position: relative;
  z-index: 2;
  cursor: col-resize;
  background: transparent;
  transition: background 0.12s;
}

.sidebar-resizer::after {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: 2px;
  width: 2px;
  background: transparent;
  border-radius: 2px;
  transition: background 0.12s;
}

.sidebar-resizer:hover::after,
.sidebar-resizer.is-active::after {
  background: var(--sqlgen-accent);
}

.sidebar-head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 12px;
  border-bottom: 1px solid var(--sqlgen-border);
}

.session-scope {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px 8px;
}

.scope-hint {
  min-width: 0;
  font-size: 11px;
  color: var(--sqlgen-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.new-chat-btn {
  flex: 1 1 auto;
}

.session-list {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 8px;
}

.session-item {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  min-width: 0;
  overflow: hidden;
  padding: 9px 10px;
  margin-bottom: 4px;
  text-align: left;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.12s;
}

.session-item:hover {
  background: #f4f6f9;
}

.session-item.is-active {
  background: var(--sqlgen-accent-soft);
  border-color: #c7d8f2;
}

.session-title {
  font-size: 13px;
  color: var(--sqlgen-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding-right: 18px;
}

.session-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  overflow: hidden;
  font-size: 11px;
  color: var(--sqlgen-text-muted);
}

.session-meta > span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-delete {
  position: absolute;
  top: 8px;
  right: 6px;
  display: none;
  font-size: 14px;
  color: var(--sqlgen-text-muted);
}

.session-delete:hover {
  color: var(--el-color-danger);
}

.session-item:hover .session-delete {
  display: inline-flex;
}

.session-empty {
  padding: 20px 0;
}

.session-error {
  margin: 10px 0 0;
  padding: 0 6px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--sqlgen-text-muted);
  text-align: center;
}

.sidebar-foot {
  flex: 0 0 auto;
  padding: 8px 12px;
  border-top: 1px solid var(--sqlgen-border);
}

.sidebar-foot-hint {
  font-size: 11px;
  color: var(--sqlgen-text-muted);
}

/* ---------- 主对话区 ---------- */
.header-kb {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 2px;
}

.session-kb {
  color: var(--sqlgen-text-muted);
}

.schema-hint {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin: 12px 16px;
  padding: 10px 12px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--sqlgen-text-secondary);
  background: var(--sqlgen-accent-soft);
  border-radius: 8px;
}

.chat-main {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.chat-header {
  flex: 0 0 auto;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 24px 12px;
  background: var(--sqlgen-panel);
  border-bottom: 1px solid var(--sqlgen-border);
}

.header-left {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
}

.sidebar-toggle {
  margin-top: 2px;
  color: var(--sqlgen-text-muted);
}

.chat-header .page-title {
  font-size: 17px;
}

.chat-scroll {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
}

.chat-inner {
  width: 100%;
  max-width: 1140px;
  margin: 0 auto;
  padding: 24px 28px 32px;
}

/* 空态 */
.chat-empty {
  padding: 64px 0 28px;
  text-align: center;
}

.empty-title {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--sqlgen-text);
}

.empty-desc {
  margin: 8px 0 16px;
  font-size: 13.5px;
  color: var(--sqlgen-text-muted);
}

.empty-format-guide {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
  max-width: 780px;
  margin: 0 auto 22px;
  padding: 8px 14px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--sqlgen-text-secondary);
  background: var(--sqlgen-accent-soft);
  border: 1px solid var(--sqlgen-accent-border);
  border-radius: 10px;
}

.format-guide-text strong {
  color: var(--sqlgen-text);
  font-weight: 600;
}

.example-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}

.example-chip {
  padding: 8px 16px;
  font-size: 13px;
  color: var(--sqlgen-text-secondary);
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: 999px;
  box-shadow: var(--sqlgen-shadow-xs);
  cursor: pointer;
  transition: all 0.16s ease;
}

.example-chip:hover {
  color: var(--sqlgen-accent);
  border-color: var(--sqlgen-accent-border);
  background: var(--sqlgen-accent-soft);
  transform: translateY(-1px);
  box-shadow: var(--sqlgen-shadow-sm);
}

/* 消息流 */
.chat-turn {
  margin-bottom: 24px;
}

.user-row {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 12px;
}

.user-bubble {
  max-width: 76%;
  padding: 10px 16px;
  font-size: 14px;
  line-height: 1.65;
  color: #fff;
  white-space: pre-wrap;
  word-break: break-word;
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  box-shadow: 0 3px 10px rgb(37 99 235 / 20%);
  border-radius: 14px 14px 3px 14px;
}

.assistant-row {
  display: flex;
  gap: 12px;
}

.assistant-avatar {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  margin-top: 2px;
  border-radius: 9px;
  background: var(--sqlgen-accent-soft);
  border: 1px solid var(--sqlgen-accent-border);
  color: var(--sqlgen-accent);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.assistant-body {
  flex: 1 1 auto;
  min-width: 0;
}

/* 生成中 */
.pending-card {
  padding: 16px 18px;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: var(--sqlgen-radius-md);
  box-shadow: var(--sqlgen-shadow-xs);
}

.pending-hint {
  margin: 10px 0 0;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

/* SQL 卡片 */
.assistant-card {
  overflow: hidden;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: var(--sqlgen-radius-md);
  box-shadow: var(--sqlgen-shadow-xs);
}

.card-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--sqlgen-border-subtle);
}

/* O9：语义告警条（warnings / nullColumns） */
.turn-warning-alert {
  margin: 10px 16px 0;
}

.turn-warning-list {
  margin: 0;
  padding-left: 18px;
  font-size: 12px;
  line-height: 1.65;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.turn-warning-list li + li {
  margin-top: 2px;
}

@media (max-width: 640px) {
  .turn-warning-alert {
    margin: 8px 12px 0;
  }
}

.card-meta {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  font-variant-numeric: tabular-nums;
}

.insight {
  padding: 12px 16px;
  border-bottom: 1px solid var(--sqlgen-border);
}

.insight-title {
  margin: 0 0 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--sqlgen-text-secondary);
}

.insight-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--sqlgen-text);
}

.insight-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 8px;
  font-size: 12px;
}

.insight-label {
  flex: 0 0 auto;
  padding-top: 2px;
  color: var(--sqlgen-text-muted);
}

.assumption-list {
  margin: 0;
  padding-left: 16px;
  color: var(--sqlgen-text-secondary);
  line-height: 1.7;
}

.table-tag-list {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.table-tag {
  max-width: 100%;
  height: auto;
  padding: 2px 7px;
  line-height: 1.45;
  white-space: normal;
  word-break: break-all;
}

.table-tag-schema {
  color: var(--sqlgen-text-muted);
  font-weight: 400;
}

.preview-section {
  padding: 12px 16px 14px;
}

.preview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.preview-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--sqlgen-text-secondary);
}

.preview-meta {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  font-variant-numeric: tabular-nums;
}

.exec-error {
  margin: 12px 16px;
}

.exec-error-text {
  margin: 2px 0 0;
  font-family: 'Cascadia Mono', Consolas, monospace;
  font-size: 12px;
  line-height: 1.7;
  word-break: break-all;
}

.skipped-hint,
.unverified-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 12px 16px;
  padding: 10px 12px;
  font-size: 13px;
  color: var(--sqlgen-text-secondary);
  background: #f7f8fa;
  border-radius: 8px;
}

.skipped-hint {
  flex-direction: column;
  align-items: flex-start;
}

.skipped-line {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.skipped-reason {
  margin: 0;
  padding-left: 2px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--sqlgen-text-muted);
  word-break: break-all;
}

.unverified-row .el-button {
  flex: 0 0 auto;
}

.card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 16px;
  border-top: 1px solid var(--sqlgen-border);
}

.footer-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.review-question {
  margin-bottom: 14px;
  padding: 10px 12px;
  background: #f8fafc;
  border: 1px solid var(--sqlgen-border);
  border-radius: 8px;
}

.review-question-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 4px;
}

.review-question-label {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.review-question-id {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.review-question-text {
  font-size: 13px;
  line-height: 1.6;
  color: var(--sqlgen-text);
  white-space: pre-wrap;
  word-break: break-word;
}

.review-issue-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.review-issue-group :deep(.el-checkbox) {
  margin-right: 0;
}

.review-note-hint {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--sqlgen-text-muted);
}

.footer-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
}

.message-id-badge {
  padding: 1px 7px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--sqlgen-accent);
  background: var(--sqlgen-accent-soft);
  border: 1px solid #c7d8f2;
  border-radius: 999px;
  cursor: pointer;
  transition: border-color 0.15s;
}

.message-id-badge:hover {
  border-color: var(--sqlgen-accent);
}

.footer-note {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

/* 失败气泡 */
.error-bubble {
  padding: 12px;
  background: #fff4f2;
  border: 1px solid #ffd6d0;
  border-radius: 10px;
}

.error-text {
  margin: 2px 0 0;
  font-size: 13px;
  line-height: 1.7;
  word-break: break-word;
}

.error-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
}

.error-hint {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.quota-hint {
  font-size: 12px;
  color: var(--el-color-warning);
}

/* 输入区 */
.chat-composer {
  flex: 0 0 auto;
  padding: 12px 28px 14px;
  background: var(--sqlgen-panel);
  border-top: 1px solid var(--sqlgen-border);
  box-shadow: 0 -2px 10px rgb(15 23 42 / 3%);
}

/* ---------- 提问模板（M17） ---------- */
.question-template {
  max-width: 1140px;
  margin: 0 auto 10px;
  padding: 10px 14px;
  background: var(--sqlgen-bg-subtle);
  border: 1px solid var(--sqlgen-border);
  border-radius: 10px;
}

.template-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.template-title {
  font-size: 13px;
  font-weight: 600;
}

.template-tip {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.template-actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.template-text {
  margin-top: 8px;
  padding: 8px 10px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--sqlgen-text-secondary);
  background: #fff;
  border: 1px dashed var(--sqlgen-border);
  border-radius: 8px;
  user-select: text;
}

.question-validation {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 8px;
  padding: 8px 10px;
  font-size: 12px;
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
  border-radius: 8px;
}

.validation-item {
  line-height: 1.5;
}

.composer-box {
  max-width: 1140px;
  margin: 0 auto;
}

.composer-input :deep(textarea) {
  font-size: 14px;
  line-height: 1.6;
}

.composer-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 8px;
}

.composer-hint {
  margin-right: auto;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.composer-template-btn {
  font-size: 12px;
}

.mock-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--sqlgen-border);
}

.mock-label,
.mock-hint {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.mock-hint {
  margin-left: auto;
}
</style>
