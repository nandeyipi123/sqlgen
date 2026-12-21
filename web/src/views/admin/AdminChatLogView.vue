<script setup lang="ts">
/**
 * 问答日志（M6）
 * 按当前知识库查看问答记录；后端 M12 前不支持 dsId 时按 SQL 表名前缀兜底过滤。
 */
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { CopyDocument, Refresh, Search } from '@element-plus/icons-vue'

import { createAdminReviewFromMessage, getChatLogs } from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { AdminReviewFromMessagePayload, ChatLogItem, ExecStatus } from '@/api/types'
import StatusBadge from '@/components/StatusBadge.vue'
import { ISSUE_TYPE_OPTIONS } from '@/constants/review'
import { useKnowledgeStore } from '@/stores/knowledge'
import { useReviewStore } from '@/stores/review'
import { copyText } from '@/utils/clipboard'
import { kbEmptyText, sqlBelongsToKb } from '@/utils/kb-filter'

const EXEC_STATUS_FILTER_OPTIONS: Array<{ value: ExecStatus; label: string }> = [
  { value: 'OK', label: 'OK 成功' },
  { value: 'SCHEMA_OK', label: 'SCHEMA_OK 结构通过' },
  { value: 'ERROR', label: 'ERROR 失败' },
  { value: 'UNVERIFIED', label: 'UNVERIFIED 待验证' },
  { value: 'SKIPPED', label: 'SKIPPED 未验证' },
]

interface ChatLogFilters {
  messageId: string
  operatorName: string
  dateRange: string[]
  execStatus: ExecStatus | ''
  keyword: string
}

const kb = useKnowledgeStore()
const reviewStore = useReviewStore()
const router = useRouter()
const route = useRoute()
const pending = ref(false)
const loading = ref(false)
const items = ref<ChatLogItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const expandedRowKeys = ref<number[]>([])

const filters = reactive<ChatLogFilters>({
  messageId: '',
  operatorName: '',
  dateRange: [],
  execStatus: '',
  keyword: '',
})

const reviewDialog = reactive({
  visible: false,
  saving: false,
  messageId: 0,
  question: '',
  issueTypes: [] as string[],
  userNote: '',
  noteError: '',
})

function openReviewDialog(row: unknown): void {
  const item = row as ChatLogItem
  reviewDialog.messageId = item.id
  reviewDialog.question = item.question ?? ''
  reviewDialog.issueTypes = []
  reviewDialog.userNote = ''
  reviewDialog.noteError = ''
  reviewDialog.visible = true
}

function goReviews(): void {
  void router.push('/admin/reviews')
}

async function submitReviewFromMessage(): Promise<void> {
  const note = reviewDialog.userNote.trim()
  if (note === '') {
    reviewDialog.noteError = '请填写具体错在哪里，不能留空'
    ElMessage.warning('请填写具体错在哪里，不能留空')
    return
  }
  if (reviewDialog.messageId <= 0) return
  reviewDialog.saving = true
  try {
    const payload: AdminReviewFromMessagePayload = {
      messageId: reviewDialog.messageId,
      userNote: note,
    }
    if (reviewDialog.issueTypes.length > 0) payload.issueTypes = [...reviewDialog.issueTypes]
    await createAdminReviewFromMessage(payload)
    reviewDialog.visible = false
    reviewDialog.noteError = ''
    ElMessage.success('已转入待审查')
    await loadList()
    await reviewStore.refreshPendingCount(kb.currentKbId)
  } catch (error) {
    ElMessage.error(toErrorMessage(error, '标记待审查失败'))
  } finally {
    reviewDialog.saving = false
  }
}

function routeMessageIdValue(raw: unknown): string {
  if (typeof raw === 'string') return raw.trim()
  if (typeof raw === 'number') return String(raw)
  if (Array.isArray(raw)) {
    for (const value of raw) {
      if (typeof value === 'string' && value.trim() !== '') return value.trim()
    }
  }
  return ''
}

/** 解析问答 ID 输入：支持 #123 / 123；空串返回 undefined，非法返回 null */
function parseMessageIdInput(raw: string, notify: boolean): number | undefined | null {
  const text = raw.trim().replace(/^#/, '').trim()
  if (text === '') return undefined
  if (!/^\d+$/.test(text)) {
    if (notify) ElMessage.warning('问答 ID 应为正整数')
    return null
  }
  const value = Number(text)
  if (!Number.isSafeInteger(value) || value <= 0) {
    if (notify) ElMessage.warning('问答 ID 应为正整数')
    return null
  }
  return value
}

function applyFilters(): void {
  const parsed = parseMessageIdInput(filters.messageId, true)
  if (parsed === null) return
  page.value = 1
  void loadList()
}

function resetFilters(): void {
  filters.messageId = ''
  filters.operatorName = ''
  filters.dateRange = []
  filters.execStatus = ''
  filters.keyword = ''
  page.value = 1
  void loadList()
}

function syncMessageIdFromRoute(): void {
  const raw = routeMessageIdValue(route.query.messageId)
  if (raw === '') return
  const parsed = parseMessageIdInput(raw, false)
  if (parsed === null || parsed === undefined) return
  filters.messageId = String(parsed)
}

async function copyMessageId(row: unknown): Promise<void> {
  const item = row as ChatLogItem
  const id = typeof item.id === 'number' && Number.isFinite(item.id) ? item.id : 0
  if (id <= 0) return
  const copied = await copyText(String(id))
  if (copied) ElMessage.success(`已复制问答 ID #${id}`)
  else ElMessage.error('复制失败，请手动选中复制')
}

async function copyFormattedSql(row: unknown): Promise<void> {
  const item = row as ChatLogItem
  const pretty = typeof item.sqlPretty === 'string' ? item.sqlPretty : ''
  const raw = typeof item.sql === 'string' ? item.sql : ''
  const sql = pretty.trim() !== '' ? pretty : raw
  if (sql.trim() === '') {
    ElMessage.warning('该问答没有可复制的 SQL')
    return
  }
  const copied = await copyText(sql)
  if (copied) ElMessage.success('已复制格式化 SQL（可直接粘贴到 Navicat）')
  else ElMessage.error('复制失败，请手动选中复制')
}

async function loadList(): Promise<void> {
  loading.value = true
  try {
    const parsedMessageId = parseMessageIdInput(filters.messageId, false)
    const messageId = parsedMessageId === null || parsedMessageId === undefined ? undefined : parsedMessageId
    const range = Array.isArray(filters.dateRange) ? filters.dateRange : []
    const dateFrom = typeof range[0] === 'string' && range[0] !== '' ? range[0] : undefined
    const dateTo = typeof range[1] === 'string' && range[1] !== '' ? range[1] : undefined
    const result = await getChatLogs({
      dsId: kb.currentKbId,
      page: page.value,
      size: pageSize.value,
      messageId,
      operatorName: filters.operatorName.trim() === '' ? undefined : filters.operatorName.trim(),
      dateFrom,
      dateTo,
      execStatus: filters.execStatus === '' ? undefined : filters.execStatus,
      keyword: filters.keyword.trim() === '' ? undefined : filters.keyword.trim(),
    })
    if (result.dsScoped) {
      items.value = result.list
      total.value = result.total
    } else {
      items.value = result.list.filter((item) => sqlBelongsToKb(item.sql ?? '', kb.currentKbId))
      total.value = items.value.length
    }
    if (messageId !== undefined && items.value.length === 1) {
      const only = items.value[0]
      expandedRowKeys.value = only !== undefined ? [only.id] : []
    } else {
      expandedRowKeys.value = []
    }
    pending.value = false
  } catch (error) {
    if (isApiNotFound(error)) {
      pending.value = true
      return
    }
    items.value = []
    total.value = 0
    expandedRowKeys.value = []
    console.error('[chat-log] 加载失败', toErrorMessage(error, '加载问答日志失败'))
  } finally {
    loading.value = false
  }
}

/** 数字字段空值/类型保护（失败消息可能无 LLM 日志） */
function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

function formatCost(cost: number | null | undefined): string {
  return isFiniteNumber(cost) ? `¥${cost.toFixed(4)}` : '—'
}

function formatTokens(promptTokens: number | null | undefined, completionTokens: number | null | undefined): string {
  if (!isFiniteNumber(promptTokens) || !isFiniteNumber(completionTokens)) return '—'
  return String(promptTokens + completionTokens)
}

function formatElapsed(elapsedMs: number | null | undefined): string {
  return isFiniteNumber(elapsedMs) ? `${elapsedMs} ms` : '—'
}

function formatRowCount(rowCount: number | null | undefined): string {
  return isFiniteNumber(rowCount) ? String(rowCount) : '—'
}

/** 字符串字段空值保护：null/undefined/空白统一显示 — */
function displayText(value: string | null | undefined): string {
  return typeof value === 'string' && value.trim() !== '' ? value : '—'
}

function handlePageChange(nextPage: number): void {
  page.value = nextPage
  void loadList()
}

function handleSizeChange(size: number): void {
  pageSize.value = size
  page.value = 1
  void loadList()
}

watch(
  () => kb.currentKbId,
  () => {
    page.value = 1
    void loadList()
  },
)

watch(
  () => route.query.messageId,
  () => {
    const raw = routeMessageIdValue(route.query.messageId)
    if (raw === '') {
      filters.messageId = ''
      page.value = 1
      void loadList()
      return
    }
    const parsed = parseMessageIdInput(raw, false)
    if (parsed === null || parsed === undefined) return
    filters.messageId = String(parsed)
    page.value = 1
    void loadList()
  },
)

onMounted(async () => {
  void kb.load()
  syncMessageIdFromRoute()
  await loadList()
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">问答日志</h2>
        <p class="page-subtitle">查看问答记录、执行状态与失败原因，方便核对模型表现。</p>
        <el-tag class="kb-tag" size="small" type="info" effect="plain">知识库：{{ kb.kbName(kb.currentKbId) }}</el-tag>
      </div>
      <el-button :icon="Refresh" :loading="loading" @click="loadList">刷新</el-button>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口暂不可用"
      description="问答日志接口开发中，页面已按契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <el-input
          v-model="filters.messageId"
          class="filter-id-input"
          size="small"
          clearable
          placeholder="问答 ID，如 123"
          @keydown.enter="applyFilters"
          @clear="applyFilters"
        />
        <el-input
          v-model="filters.operatorName"
          class="filter-operator-input"
          size="small"
          clearable
          placeholder="使用人"
          @keydown.enter="applyFilters"
          @clear="applyFilters"
        />
        <el-date-picker
          v-model="filters.dateRange"
          class="filter-date"
          type="daterange"
          value-format="YYYY-MM-DD"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          clearable
          size="small"
          @change="applyFilters"
        />
        <el-select
          v-model="filters.execStatus"
          class="filter-status"
          size="small"
          clearable
          placeholder="全部执行状态"
          @change="applyFilters"
        >
          <el-option
            v-for="option in EXEC_STATUS_FILTER_OPTIONS"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <el-input
          v-model="filters.keyword"
          class="filter-keyword"
          size="small"
          clearable
          :prefix-icon="Search"
          placeholder="问题或 SQL 关键词"
          @keydown.enter="applyFilters"
          @clear="applyFilters"
        />
        <el-button size="small" type="primary" @click="applyFilters">查询</el-button>
        <el-button size="small" @click="resetFilters">重置</el-button>
      </div>
    </el-card>

    <el-card shadow="never">
      <el-table
        v-loading="loading"
        :data="items"
        size="small"
        border
        row-key="id"
        :expand-row-keys="expandedRowKeys as unknown as string[]"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '问答记录')"
      >
        <el-table-column type="expand" width="36">
          <template #default="{ row }">
            <div class="log-detail">
              <div class="detail-label detail-label-row">
                <span>SQL</span>
                <el-button link type="primary" size="small" :icon="CopyDocument" @click="copyFormattedSql(row)">
                  复制格式化 SQL
                </el-button>
              </div>
              <pre class="detail-sql mono">{{ displayText(row.sql) }}</pre>
              <template v-if="typeof row.explain === 'string' && row.explain !== ''">
                <div class="detail-label">解释</div>
                <div class="detail-text">{{ row.explain }}</div>
              </template>
              <template v-if="typeof row.execError === 'string' && row.execError !== ''">
                <div class="detail-label">执行错误</div>
                <div class="detail-text error-text">{{ row.execError }}</div>
              </template>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="问答 ID" width="105" align="center">
          <template #default="{ row }">
            <el-tooltip content="点击复制问答 ID" placement="top">
              <el-button link type="primary" size="small" class="mono" @click="copyMessageId(row)">
                #{{ row.id }}
              </el-button>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="createdAt" label="时间" width="150">
          <template #default="{ row }">
            <span class="muted time-text">{{ displayText(row.createdAt) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="operatorName" label="使用人" width="110">
          <template #default="{ row }">{{ displayText(row.operatorName) }}</template>
        </el-table-column>
        <el-table-column prop="question" label="问题" min-width="260">
          <template #default="{ row }">
            <el-tooltip :content="displayText(row.question)" placement="top">
              <span class="question-text">{{ displayText(row.question) }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="110" align="center">
          <template #default="{ row }">
            <StatusBadge v-if="row.execStatus !== null && row.execStatus !== undefined" :exec-status="row.execStatus" />
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="行数" width="70" align="right">
          <template #default="{ row }">{{ formatRowCount(row.rowCount) }}</template>
        </el-table-column>
        <el-table-column label="耗时" width="80" align="right">
          <template #default="{ row }">{{ formatElapsed(row.elapsedMs) }}</template>
        </el-table-column>
        <el-table-column label="tokens" width="90" align="right">
          <template #default="{ row }">{{ formatTokens(row.promptTokens, row.completionTokens) }}</template>
        </el-table-column>
        <el-table-column label="费用" width="90" align="right">
          <template #default="{ row }">{{ formatCost(row.cost) }}</template>
        </el-table-column>
        <el-table-column label="审查" width="120" align="center" fixed="right">
          <template #default="{ row }">
            <el-tag
              v-if="row.reviewStatus === 'PENDING'"
              type="warning"
              size="small"
              effect="plain"
              class="review-tag-link"
              @click="goReviews"
            >
              待处理
            </el-tag>
            <el-tag v-else-if="row.reviewStatus === 'RESOLVED'" type="success" size="small" effect="plain">
              已处理
            </el-tag>
            <el-tag v-else-if="row.reviewStatus === 'IGNORED'" type="info" size="small" effect="plain">
              已忽略
            </el-tag>
            <el-button v-else link type="primary" size="small" @click="openReviewDialog(row)">
              标记待审查
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          :current-page="page"
          :page-size="pageSize"
          :total="total"
          :page-sizes="[20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <!-- 标记待审查 -->
    <el-dialog v-model="reviewDialog.visible" title="标记待审查" width="560px" :close-on-click-modal="false">
      <div class="review-question">
        <div class="review-question-label">原问题</div>
        <div class="review-question-text">{{ reviewDialog.question !== '' ? reviewDialog.question : '—' }}</div>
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
        <el-button type="primary" :loading="reviewDialog.saving" @click="submitReviewFromMessage">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.kb-tag {
  margin-top: 8px;
}

.pending-alert {
  margin-bottom: 14px;
}

.filter-card {
  margin-bottom: 14px;
}

.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.filter-id-input {
  width: 130px;
}

.filter-operator-input {
  width: 140px;
}

.filter-date {
  width: 260px;
}

.filter-status {
  width: 160px;
}

.filter-keyword {
  width: 200px;
}

.muted {
  color: var(--sqlgen-text-muted);
}

.time-text {
  font-size: 12px;
}

.question-text {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.log-detail {
  padding: 8px 16px 12px;
}

.detail-label {
  margin: 8px 0 4px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.detail-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.detail-sql {
  margin: 0;
  padding: 10px 12px;
  overflow-x: auto;
  font-size: 12px;
  line-height: 1.6;
  background: #f6f8fa;
  border-radius: 8px;
  white-space: pre-wrap;
  word-break: break-all;
}

.detail-text {
  font-size: 13px;
  line-height: 1.6;
  color: var(--sqlgen-text-secondary);
}

.error-text {
  color: var(--el-color-danger);
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.review-tag-link {
  cursor: pointer;
}

.review-question {
  margin-bottom: 14px;
  padding: 10px 12px;
  background: #f8fafc;
  border: 1px solid var(--sqlgen-border);
  border-radius: 8px;
}

.review-question-label {
  margin-bottom: 4px;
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
</style>
