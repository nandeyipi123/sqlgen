<script setup lang="ts">
/**
 * SSE 客户端自测页（仅开发环境注册，生产构建不包含）
 *
 * 两块内容：
 * 1. 纯解析器用例：不依赖后端，覆盖 粘包 / 半包 / 拆行 / CRLF / 注释 / EOF 收尾 等边界
 * 2. 在线流式测试：直连真实后端 SSE 接口，验证 fetch + Authorization + AbortController
 */
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { CircleCheck, CircleClose, Delete, Refresh, VideoPause, VideoPlay } from '@element-plus/icons-vue'

import { getToken } from '@/utils/auth-storage'
import { isAbortError, SseParser, ssePost, type SseEvent } from '@/utils/sse'

// ---------------------------------------------------------------------------
// 一、纯解析器用例
// ---------------------------------------------------------------------------

interface ParserCase {
  name: string
  chunks: string[]
  expected: SseEvent[]
}

interface ParserCaseResult extends ParserCase {
  passed: boolean
  actualText: string
  expectedText: string
}

const CASES: ParserCase[] = [
  {
    name: '标准事件：event + data + 空行',
    chunks: ['event: stage\ndata: {"stage":"RECALL","msg":"正在匹配表结构..."}\n\n'],
    expected: [{ event: 'stage', data: '{"stage":"RECALL","msg":"正在匹配表结构..."}' }],
  },
  {
    name: '粘包：一个 chunk 里含 3 个事件',
    chunks: [
      'event: stage\ndata: {"stage":"RECALL"}\n\n' +
        'event: stage\ndata: {"stage":"GENERATING"}\n\n' +
        'event: result\ndata: {"sessionId":12}\n\n',
    ],
    expected: [
      { event: 'stage', data: '{"stage":"RECALL"}' },
      { event: 'stage', data: '{"stage":"GENERATING"}' },
      { event: 'result', data: '{"sessionId":12}' },
    ],
  },
  {
    name: '半包：事件被拆成两个 chunk（切在 JSON 中间）',
    chunks: ['event: stage\ndata: {"stage":"GEN', 'ERATING","msg":"正在生成 SQL..."}\n\n'],
    expected: [{ event: 'stage', data: '{"stage":"GENERATING","msg":"正在生成 SQL..."}' }],
  },
  {
    name: '半包：CRLF 的 \\r 与 \\n 被拆到两个 chunk',
    chunks: ['event: stage\ndata: {"stage":"RECALL"}\r', '\n\r\n'],
    expected: [{ event: 'stage', data: '{"stage":"RECALL"}' }],
  },
  {
    name: 'CRLF 换行',
    chunks: ['event: stage\r\ndata: {"a":1}\r\n\r\n'],
    expected: [{ event: 'stage', data: '{"a":1}' }],
  },
  {
    name: '逐字符喂入：模拟最极端的半包',
    chunks: 'event: stage\ndata: {"stage":"VALIDATING"}\n\n'.split(''),
    expected: [{ event: 'stage', data: '{"stage":"VALIDATING"}' }],
  },
  {
    name: 'EOF 收尾：最后一个事件没有结尾空行（宽容处理）',
    chunks: ['event: stage\ndata: {"stage":"RECALL"}\n\nevent: result\ndata: {"sessionId":12}'],
    expected: [
      { event: 'stage', data: '{"stage":"RECALL"}' },
      { event: 'result', data: '{"sessionId":12}' },
    ],
  },
  {
    name: '注释行 / id / 未知字段',
    chunks: [': keep-alive\n\n', 'event: stage\nid: 7\nretry: 3000\ndata: {"a":1}\n\n'],
    expected: [{ event: 'stage', data: '{"a":1}', id: '7' }],
  },
  {
    name: '多行 data 合并（按 SSE 规范；契约要求单行，仅验证兼容性）',
    chunks: ['event: msg\ndata: line1\ndata: line2\n\n'],
    expected: [{ event: 'msg', data: 'line1\nline2' }],
  },
  {
    name: '只有 event 没有 data：不产生事件',
    chunks: ['event: ping\n\n'],
    expected: [],
  },
  {
    name: 'data 内含冒号与中文',
    chunks: ['data: {"url":"http://127.0.0.1:8080/api","msg":"成功"}\n\n'],
    expected: [{ event: 'message', data: '{"url":"http://127.0.0.1:8080/api","msg":"成功"}' }],
  },
]

function runCase(item: ParserCase): ParserCaseResult {
  const parser = new SseParser()
  const actual: SseEvent[] = []
  for (const chunk of item.chunks) actual.push(...parser.feed(chunk))
  actual.push(...parser.end())
  const expectedText = JSON.stringify(item.expected)
  const actualText = JSON.stringify(actual)
  return { ...item, passed: expectedText === actualText, actualText, expectedText }
}

const parserResults = ref<ParserCaseResult[]>(CASES.map(runCase))
const passedCount = computed<number>(() => parserResults.value.filter((item) => item.passed).length)

function rerunParserCases(): void {
  parserResults.value = CASES.map(runCase)
}

// ---------------------------------------------------------------------------
// 二、在线流式测试（真实后端）
// ---------------------------------------------------------------------------

interface LiveEventRow {
  seq: number
  elapsedMs: number
  event: string
  data: string
}

type LiveStatus = 'idle' | 'running' | 'done' | 'stopped' | 'failed'

const liveForm = reactive({
  url: '/api/chat/messages',
  body: '{\n  "sessionId": null,\n  "question": "上个月城东供电所的欠费客户清单"\n}',
})

const liveRows = ref<LiveEventRow[]>([])
const liveStatus = ref<LiveStatus>('idle')
const liveMessage = ref('')
const liveElapsed = ref(0)
const tokenPresent = computed<boolean>(() => getToken('user') !== '')

let abortController: AbortController | null = null
let startedAt = 0
let elapsedTimer: ReturnType<typeof setInterval> | undefined

const liveStatusText = computed<string>(() => {
  switch (liveStatus.value) {
    case 'running':
      return '接收中'
    case 'done':
      return '已完成'
    case 'stopped':
      return '已断开'
    case 'failed':
      return '失败'
    default:
      return '未开始'
  }
})

const liveStatusTagType = computed<'info' | 'success' | 'warning' | 'danger'>(() => {
  switch (liveStatus.value) {
    case 'running':
      return 'warning'
    case 'done':
      return 'success'
    case 'stopped':
      return 'info'
    case 'failed':
      return 'danger'
    default:
      return 'info'
  }
})

function formatSeconds(ms: number): string {
  return `${(ms / 1000).toFixed(2)} s`
}

async function startLive(): Promise<void> {
  if (liveStatus.value === 'running') return

  let body: unknown
  try {
    body = JSON.parse(liveForm.body)
  } catch {
    ElMessage.error('请求体不是合法 JSON，请检查后再试')
    return
  }

  liveRows.value = []
  liveMessage.value = ''
  liveStatus.value = 'running'
  startedAt = performance.now()
  liveElapsed.value = 0
  abortController = new AbortController()
  const signal = abortController.signal

  elapsedTimer = setInterval(() => {
    liveElapsed.value = performance.now() - startedAt
  }, 100)

  let seq = 0
  try {
    await ssePost(liveForm.url, body, {
      signal,
      shouldStop: ({ event }) => event === 'result' || event === 'error',
      onEvent: (event) => {
        seq += 1
        liveRows.value.push({
          seq,
          elapsedMs: performance.now() - startedAt,
          event: event.event,
          data: event.data,
        })
      },
    })
    liveStatus.value = 'done'
    liveMessage.value = `流正常结束，共收到 ${seq} 个事件（收到 result/error 会主动关闭连接）`
  } catch (error) {
    if (isAbortError(error)) {
      liveStatus.value = 'stopped'
      liveMessage.value = '已主动断开连接（AbortController + reader.cancel）'
    } else {
      liveStatus.value = 'failed'
      liveMessage.value = error instanceof Error ? error.message : '请求失败'
    }
  } finally {
    if (elapsedTimer !== undefined) {
      clearInterval(elapsedTimer)
      elapsedTimer = undefined
    }
    liveElapsed.value = performance.now() - startedAt
    abortController = null
  }
}

function stopLive(): void {
  abortController?.abort()
}

function clearLive(): void {
  if (liveStatus.value === 'running') return
  liveRows.value = []
  liveMessage.value = ''
  liveStatus.value = 'idle'
  liveElapsed.value = 0
}

onBeforeUnmount(() => {
  abortController?.abort()
  if (elapsedTimer !== undefined) clearInterval(elapsedTimer)
})
</script>

<template>
  <div class="sse-test-page">
    <header class="page-header">
      <div>
        <h2 class="page-title">SSE 客户端自测</h2>
        <p class="page-subtitle">
          验证 utils/sse.ts：fetch + ReadableStream + TextDecoder 手写解析，支持 POST / Authorization / 主动断开。
          该页面仅开发环境（npm run dev）可访问。
        </p>
      </div>
      <el-tag type="warning" effect="plain">开发自测页</el-tag>
    </header>

    <!-- 纯解析器用例 -->
    <el-card shadow="never" class="test-card">
      <template #header>
        <div class="card-header">
          <div>
            <strong>一、纯解析器用例（不依赖后端）</strong>
            <span class="card-hint">覆盖粘包 / 半包 / 拆行 / CRLF / 注释 / EOF 收尾</span>
          </div>
          <div class="card-header-right">
            <el-tag :type="passedCount === parserResults.length ? 'success' : 'danger'" effect="plain">
              {{ passedCount }} / {{ parserResults.length }} 通过
            </el-tag>
            <el-button size="small" :icon="Refresh" @click="rerunParserCases">重跑</el-button>
          </div>
        </div>
      </template>

      <el-table :data="parserResults" size="small" border class="parser-table">
        <el-table-column prop="name" label="用例" min-width="260" />
        <el-table-column label="结果" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.passed ? 'success' : 'danger'" size="small" effect="plain">
              {{ row.passed ? '通过' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="期望事件" min-width="280">
          <template #default="{ row }">
            <div class="event-cell mono">{{ row.expectedText }}</div>
          </template>
        </el-table-column>
        <el-table-column label="实际事件" min-width="280">
          <template #default="{ row }">
            <div class="event-cell mono" :class="{ 'event-cell-error': !row.passed }">{{ row.actualText }}</div>
          </template>
        </el-table-column>
      </el-table>

      <p class="parser-note">
        <el-icon class="note-icon"><CircleCheck /></el-icon>
        JSON 字段需要调用方自行 <code>JSON.parse(event.data)</code>；解析器只负责切分事件，不猜测业务语义。
        <el-icon class="note-icon note-icon-warn"><CircleClose /></el-icon>
        失败用例会由构建 / 联调时发现，可在这里快速定位是「粘包」还是「半包」问题。
      </p>
    </el-card>

    <!-- 在线流式测试 -->
    <el-card shadow="never" class="test-card">
      <template #header>
        <div class="card-header">
          <div>
            <strong>二、在线流式测试（直连后端）</strong>
            <span class="card-hint">POST + Bearer token + 实时事件，可中途断开</span>
          </div>
          <el-tag :type="tokenPresent ? 'success' : 'warning'" effect="plain">
            {{ tokenPresent ? '已登录，可带 userToken' : '未登录：请先回主站登录' }}
          </el-tag>
        </div>
      </template>

      <el-form label-position="top" class="live-form" @submit.prevent="startLive">
        <el-form-item label="请求地址">
          <el-input v-model="liveForm.url" class="mono" placeholder="/api/chat/messages" />
        </el-form-item>
        <el-form-item label="请求体（JSON）">
          <el-input v-model="liveForm.body" type="textarea" :rows="5" class="mono live-body" />
        </el-form-item>
        <div class="live-actions">
          <el-button type="primary" :icon="VideoPlay" :loading="liveStatus === 'running'" @click="startLive">
            开始请求
          </el-button>
          <el-button :icon="VideoPause" :disabled="liveStatus !== 'running'" @click="stopLive">主动断开</el-button>
          <el-button :icon="Delete" :disabled="liveStatus === 'running'" @click="clearLive">清空记录</el-button>
          <el-divider direction="vertical" />
          <el-tag :type="liveStatusTagType" effect="plain">{{ liveStatusText }}</el-tag>
          <span class="live-meta">耗时 {{ formatSeconds(liveElapsed) }} · 事件 {{ liveRows.length }} 个</span>
        </div>
      </el-form>

      <el-alert
        v-if="liveMessage !== ''"
        class="live-message"
        :type="liveStatus === 'failed' ? 'error' : liveStatus === 'stopped' ? 'info' : 'success'"
        show-icon
        :closable="false"
        :title="liveMessage"
      />

      <el-table :data="liveRows" size="small" border class="live-table" empty-text="暂无事件，点击「开始请求」">
        <el-table-column prop="seq" label="#" width="56" align="center" />
        <el-table-column label="耗时" width="92" align="right">
          <template #default="{ row }">{{ formatSeconds(row.elapsedMs) }}</template>
        </el-table-column>
        <el-table-column prop="event" label="event" width="120">
          <template #default="{ row }">
            <el-tag size="small" :type="row.event === 'result' ? 'success' : row.event === 'error' ? 'danger' : 'info'" effect="plain">
              {{ row.event }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="data" min-width="420">
          <template #default="{ row }">
            <div class="event-cell mono">{{ row.data }}</div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<style scoped>
.sse-test-page {
  max-width: 1440px;
  margin: 0 auto;
  padding: 20px 24px 32px;
}

.test-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.card-header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-hint {
  margin-left: 10px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.parser-table :deep(.el-table__cell) {
  vertical-align: top;
}

.event-cell {
  max-height: 96px;
  overflow: auto;
  font-size: 12px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-all;
  color: var(--sqlgen-text-secondary);
}

.event-cell-error {
  color: var(--el-color-danger);
}

.parser-note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 12px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--sqlgen-text-muted);
}

.note-icon {
  margin-top: 3px;
  color: var(--el-color-success);
}

.note-icon-warn {
  color: var(--el-color-danger);
}

.live-form :deep(.el-form-item) {
  margin-bottom: 14px;
}

.live-body :deep(textarea) {
  font-family: 'Cascadia Mono', Consolas, 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
}

.live-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.live-meta {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.live-message {
  margin-bottom: 12px;
}

.live-table :deep(.el-table__cell) {
  vertical-align: top;
}
</style>
