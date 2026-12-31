<script setup lang="ts">
/**
 * 问题审查（SQL 问题审查闭环）
 * 列表展示待处理 / 已处理 / 已忽略；审查抽屉查看问题现场、新窗口补知识库、
 * 填写处理归因与修正 SQL，归档并可选写入/同步范例库。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CopyDocument, Delete, Refresh, RefreshLeft, Search } from '@element-plus/icons-vue'

import { deleteAdminReview, getAdminReviews, updateAdminReview } from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type {
  AdminReviewUpdatePayload,
  SqlReviewCounts,
  SqlReviewExampleResult,
  SqlReviewItem,
  SqlReviewStatus,
} from '@/api/types'
import StatusBadge from '@/components/StatusBadge.vue'
import { EXAMPLE_DOMAIN_OPTIONS, ISSUE_TYPE_OPTIONS, RESOLUTION_TYPE_OPTIONS } from '@/constants/review'
import { useKnowledgeStore } from '@/stores/knowledge'
import { useReviewStore } from '@/stores/review'
import { copyText } from '@/utils/clipboard'
import { kbEmptyText } from '@/utils/kb-filter'
import { promptExampleTableChanges } from '@/utils/missing-tables'

type StatusTab = SqlReviewStatus | 'ALL'
type ReviewAction = 'IGNORE' | 'RESOLVE' | 'SAVE_NOTES' | 'REOPEN' | 'SAVE' | 'DELETE'

interface QuickLink {
  label: string
  path: string
}

const QUICK_LINKS: QuickLink[] = [
  { label: '表池管理', path: '/admin/table-pool' },
  { label: '字段字典', path: '/admin/dict' },
  { label: '枚举值', path: '/admin/enums' },
  { label: '口径字典', path: '/admin/glossary' },
  { label: '范例库', path: '/admin/examples' },
]

const kb = useKnowledgeStore()
const reviewStore = useReviewStore()
const router = useRouter()

const loading = ref(false)
const pending = ref(false)
const items = ref<SqlReviewItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
let loadSeq = 0

const counts = reactive<SqlReviewCounts>({ PENDING: 0, RESOLVED: 0, IGNORED: 0 })

const filters = reactive<{
  status: StatusTab
  issueType: string
  messageId: string
  keyword: string
}>({
  status: 'PENDING',
  issueType: '',
  messageId: '',
  keyword: '',
})

const statusTabs = computed<Array<{ value: StatusTab; label: string }>>(() => [
  { value: 'PENDING', label: `待处理 (${counts.PENDING})` },
  { value: 'RESOLVED', label: `已处理 (${counts.RESOLVED})` },
  { value: 'IGNORED', label: `已忽略 (${counts.IGNORED})` },
  { value: 'ALL', label: '全部' },
])

function createEmptyReview(): SqlReviewItem {
  return {
    id: 0,
    dsId: 0,
    sessionId: null,
    messageId: 0,
    question: '',
    generatedSql: '',
    tablesUsed: [],
    execStatus: null,
    execError: null,
    issueTypes: [],
    userNote: '',
    reporterName: '',
    status: 'PENDING',
    resolutionTypes: [],
    resolutionNote: null,
    correctedSql: null,
    exampleId: null,
    resolvedBy: null,
    resolvedAt: null,
    createdAt: '',
    updatedAt: '',
  }
}

const current = ref<SqlReviewItem>(createEmptyReview())
const hasCurrent = ref(false)

const drawer = reactive({
  visible: false,
  action: '' as '' | ReviewAction,
  resolutionTypes: [] as string[],
  resolutionNote: '',
  correctedSql: '',
  saveToExample: false,
  exampleQuestion: '',
  exampleDomain: '',
})

const drawerTitle = computed<string>(() =>
  hasCurrent.value ? `问题审查 #${current.value.id}` : '问题审查',
)

const exampleToggleLabel = computed<string>(() => {
  const item = current.value
  if (hasCurrent.value && hasExample(item)) return `同步更新已关联范例 #${item.exampleId}`
  return '同时写入范例库（下次同类问题自动参考）'
})

function hasExample(row: unknown): boolean {
  const item = row as SqlReviewItem
  return typeof item.exampleId === 'number' && item.exampleId > 0
}

function displayText(value: string | null | undefined): string {
  return typeof value === 'string' && value.trim() !== '' ? value : '—'
}

function safeList(value: string[] | null | undefined): string[] {
  return Array.isArray(value) ? value : []
}

function statusLabel(status: SqlReviewStatus): string {
  if (status === 'PENDING') return '待处理'
  if (status === 'RESOLVED') return '已处理'
  return '已忽略'
}

function statusTagType(status: SqlReviewStatus): 'warning' | 'success' | 'info' {
  if (status === 'PENDING') return 'warning'
  if (status === 'RESOLVED') return 'success'
  return 'info'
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

async function loadList(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  try {
    const parsedMessageId = parseMessageIdInput(filters.messageId, false)
    const messageId = parsedMessageId === null || parsedMessageId === undefined ? undefined : parsedMessageId
    const result = await getAdminReviews({
      dsId: kb.currentKbId,
      status: filters.status,
      issueType: filters.issueType === '' ? undefined : filters.issueType,
      keyword: filters.keyword.trim() === '' ? undefined : filters.keyword.trim(),
      messageId,
      page: page.value,
      size: pageSize.value,
    })
    if (seq !== loadSeq) return
    items.value = result.list
    total.value = result.total
    const nextCounts: SqlReviewCounts | null | undefined = result.counts
    if (nextCounts !== undefined && nextCounts !== null) {
      counts.PENDING = typeof nextCounts.PENDING === 'number' ? nextCounts.PENDING : 0
      counts.RESOLVED = typeof nextCounts.RESOLVED === 'number' ? nextCounts.RESOLVED : 0
      counts.IGNORED = typeof nextCounts.IGNORED === 'number' ? nextCounts.IGNORED : 0
      reviewStore.setPendingCount(counts.PENDING)
    } else {
      void reviewStore.refreshPendingCount(kb.currentKbId)
    }
    pending.value = false
  } catch (error) {
    if (seq !== loadSeq) return
    if (isApiNotFound(error)) {
      pending.value = true
      items.value = []
      total.value = 0
      return
    }
    ElMessage.error(toErrorMessage(error, '加载问题审查列表失败'))
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function applyFilters(): void {
  const parsedMessageId = parseMessageIdInput(filters.messageId, true)
  if (parsedMessageId === null) return
  page.value = 1
  void loadList()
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

// ---------------------------------------------------------------------------
// 审查抽屉
// ---------------------------------------------------------------------------

function openDrawer(row: unknown): void {
  const item = row as SqlReviewItem
  current.value = item
  hasCurrent.value = true
  drawer.resolutionTypes = Array.isArray(item.resolutionTypes) ? [...item.resolutionTypes] : []
  drawer.resolutionNote = item.resolutionNote ?? ''
  drawer.correctedSql = item.correctedSql ?? ''
  drawer.saveToExample = false
  drawer.exampleQuestion = item.question !== '' ? item.question : ''
  drawer.exampleDomain = ''
  drawer.action = ''
  drawer.visible = true
}

function openQuickLink(path: string): void {
  window.open(router.resolve(path).href, '_blank')
}

async function copyMessageId(row: unknown): Promise<void> {
  const item = row as SqlReviewItem
  const id = typeof item.messageId === 'number' && Number.isFinite(item.messageId) ? item.messageId : 0
  if (id <= 0) return
  const copied = await copyText(String(id))
  if (copied) ElMessage.success(`已复制问答 ID #${id}`)
  else ElMessage.error('复制失败，请手动选中复制')
}

function openChatLog(row: unknown): void {
  const item = row as SqlReviewItem
  const id = typeof item.messageId === 'number' && Number.isFinite(item.messageId) ? item.messageId : 0
  if (id <= 0) return
  const href = router.resolve({
    path: '/admin/chat-log',
    query: { messageId: String(id) },
  }).href
  window.open(href, '_blank')
}

async function copyCurrentSql(): Promise<void> {
  if (!hasCurrent.value) return
  const item = current.value
  const pretty = typeof item.generatedSqlPretty === 'string' ? item.generatedSqlPretty : ''
  const raw = typeof item.generatedSql === 'string' ? item.generatedSql : ''
  const sql = pretty.trim() !== '' ? pretty : raw
  if (sql.trim() === '') {
    ElMessage.warning('当前没有可复制的 SQL')
    return
  }
  const copied = await copyText(sql)
  if (copied) ElMessage.success('已复制格式化 SQL（可直接粘贴到 Navicat）')
  else ElMessage.error('复制失败，请手动选中复制')
}

function buildPayload(status?: SqlReviewStatus): AdminReviewUpdatePayload | null {
  const correctedSql = drawer.correctedSql.trim()
  const resolutionNote = drawer.resolutionNote.trim()
  if (drawer.saveToExample) {
    if (correctedSql === '') {
      ElMessage.warning('勾选写入范例库时，请先填写修正后的正确 SQL')
      return null
    }
    if (drawer.exampleQuestion.trim() === '') {
      ElMessage.warning('勾选写入范例库时，请填写范例问题描述')
      return null
    }
  }
  const payload: AdminReviewUpdatePayload = {
    resolutionTypes: [...drawer.resolutionTypes],
    resolutionNote: resolutionNote === '' ? null : resolutionNote,
    correctedSql: correctedSql === '' ? null : correctedSql,
    saveToExample: drawer.saveToExample,
  }
  if (status !== undefined) payload.status = status
  if (drawer.saveToExample) {
    payload.exampleQuestion = drawer.exampleQuestion.trim()
    payload.exampleDomain = drawer.exampleDomain === '' ? null : drawer.exampleDomain
  }
  return payload
}

function actionSuccessText(action: ReviewAction, exampleResult: SqlReviewExampleResult | null): string {
  let text = '操作成功'
  switch (action) {
    case 'IGNORE':
      text = '已忽略该问题'
      break
    case 'RESOLVE':
      text = '已标记为已处理'
      break
    case 'SAVE_NOTES':
      text = '已暂存备注'
      break
    case 'REOPEN':
      text = '已重新打开为待处理'
      break
    case 'SAVE':
      text = '修改已保存'
      break
    case 'DELETE':
      text = '已删除该审查记录'
      break
  }
  if (exampleResult !== null) {
    text += exampleResult.created
      ? '，并已写入范例库'
      : `，并已同步更新范例 #${exampleResult.exampleId}`
  }
  return text
}

function hasExampleTableChanges(result: SqlReviewExampleResult): boolean {
  return (
    (result.poolAddedTables?.length ?? 0) > 0 ||
    (result.noColumnTables?.length ?? 0) > 0 ||
    (result.missingTables?.length ?? 0) > 0
  )
}

async function runAction(action: ReviewAction): Promise<void> {
  if (!hasCurrent.value || drawer.action !== '') return
  const item = current.value
  if (action === 'DELETE') {
    await removeCurrent()
    return
  }
  let nextStatus: SqlReviewStatus | undefined
  if (action === 'IGNORE') nextStatus = 'IGNORED'
  else if (action === 'RESOLVE') nextStatus = 'RESOLVED'
  else if (action === 'SAVE_NOTES' || action === 'REOPEN') nextStatus = 'PENDING'
  const payload = buildPayload(nextStatus)
  if (payload === null) return

  drawer.action = action
  try {
    const result = await updateAdminReview(item.id, payload)
    const exampleResult = result.exampleResult ?? null
    current.value = result.review
    if (exampleResult !== null) {
      drawer.saveToExample = false
    }
    if (action === 'IGNORE' || action === 'RESOLVE' || action === 'REOPEN') {
      drawer.visible = false
    }
    ElMessage.success(actionSuccessText(action, exampleResult))
    await loadList()
    if (exampleResult !== null && hasExampleTableChanges(exampleResult)) {
      await promptExampleTableChanges(exampleResult, () => router.push('/admin/datasource'))
    }
  } catch (error) {
    ElMessage.error(toErrorMessage(error, '操作失败，请稍后重试'))
  } finally {
    drawer.action = ''
  }
}

async function removeCurrent(): Promise<void> {
  if (!hasCurrent.value || drawer.action !== '') return
  const item = current.value
  try {
    await ElMessageBox.confirm(
      `确定删除这条问题审查记录吗？删除后不可恢复。\n\n问题：${item.question !== '' ? item.question : '（无问题描述）'}`,
      '删除审查记录',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  drawer.action = 'DELETE'
  try {
    await deleteAdminReview(item.id)
    drawer.visible = false
    hasCurrent.value = false
    current.value = createEmptyReview()
    ElMessage.success('已删除该审查记录')
    await loadList()
    if (items.value.length === 0 && page.value > 1) {
      page.value -= 1
      await loadList()
    }
  } catch (error) {
    ElMessage.error(toErrorMessage(error, '删除审查记录失败'))
  } finally {
    drawer.action = ''
  }
}

watch(
  () => kb.currentKbId,
  () => {
    page.value = 1
    drawer.visible = false
    void loadList()
  },
)

onMounted(async () => {
  void kb.load()
  await loadList()
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">问题审查</h2>
        <p class="page-subtitle">查看使用中标记的错误 SQL，补充表/字段/枚举/口径或沉淀正确范例，处理完归档</p>
        <el-tag class="kb-tag" size="small" type="info" effect="plain">业务系统：{{ kb.kbName(kb.currentKbId) }}</el-tag>
      </div>
      <div class="header-actions">
        <el-button :icon="Refresh" :loading="loading" @click="loadList">刷新</el-button>
      </div>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口暂不可用"
      description="问题审查接口开发中，页面已按契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <el-input
          v-model="filters.messageId"
          class="filter-id-input"
          size="small"
          clearable
          placeholder="问答 ID"
          @keydown.enter="applyFilters"
          @blur="applyFilters"
          @clear="applyFilters"
        />
        <el-radio-group v-model="filters.status" size="small" class="status-tabs" @change="applyFilters">
          <el-radio-button v-for="tab in statusTabs" :key="tab.value" :value="tab.value">
            {{ tab.label }}
          </el-radio-button>
        </el-radio-group>
        <el-select
          v-model="filters.issueType"
          class="filter-select"
          size="small"
          clearable
          placeholder="全部问题类型"
          @change="applyFilters"
        >
          <el-option v-for="issueType in ISSUE_TYPE_OPTIONS" :key="issueType" :label="issueType" :value="issueType" />
        </el-select>
        <el-input
          v-model="filters.keyword"
          class="filter-input"
          size="small"
          clearable
          :prefix-icon="Search"
          placeholder="搜索问题 / 备注 / SQL"
          @keydown.enter="applyFilters"
          @clear="applyFilters"
        />
        <el-button size="small" type="primary" @click="applyFilters">查询</el-button>
      </div>
    </el-card>

    <el-card shadow="never">
      <el-table
        v-loading="loading"
        :data="items"
        border
        size="small"
        row-key="id"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '问题审查记录')"
      >
        <el-table-column label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small" effect="light">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="问答 ID" width="115" align="center">
          <template #default="{ row }">
            <el-tooltip content="点击在问答日志中查看详情" placement="top">
              <el-button link type="primary" size="small" class="mono" @click="openChatLog(row)">
                #{{ row.messageId }}
              </el-button>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="question" label="用户原问题" min-width="240">
          <template #default="{ row }">
            <el-tooltip :content="displayText(row.question)" placement="top">
              <span class="ellipsis-text">{{ displayText(row.question) }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="问题标签" width="190">
          <template #default="{ row }">
            <div v-if="safeList(row.issueTypes).length > 0" class="tag-list">
              <el-tag
                v-for="issueType in safeList(row.issueTypes)"
                :key="issueType"
                type="warning"
                size="small"
                effect="plain"
              >
                {{ issueType }}
              </el-tag>
            </div>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="用户指出的错处" min-width="240">
          <template #default="{ row }">
            <el-tooltip :content="displayText(row.userNote)" placement="top">
              <span class="ellipsis-text user-note-cell">{{ displayText(row.userNote) }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="关联范例" width="110" align="center">
          <template #default="{ row }">
            <el-tag v-if="hasExample(row)" type="success" size="small" effect="plain">
              范例 #{{ row.exampleId }}
            </el-tag>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="提交人/时间" width="170">
          <template #default="{ row }">
            <div class="reporter-cell">
              <span class="reporter-name">{{ displayText(row.reporterName) }}</span>
              <span class="time-text muted">{{ displayText(row.createdAt) }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDrawer(row)">
              {{ row.status === 'PENDING' ? '处理' : '查看' }}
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

    <!-- 审查处理抽屉 -->
    <el-drawer
      v-model="drawer.visible"
      :title="drawerTitle"
      size="740px"
      :close-on-click-modal="false"
    >
      <template v-if="hasCurrent">
        <div class="drawer-body">
          <!-- 1. 问题现场 -->
          <section class="drawer-section">
            <div class="section-title">问题现场</div>
            <div class="scene-meta">
              <el-tag :type="statusTagType(current.status)" size="small" effect="light">
                {{ statusLabel(current.status) }}
              </el-tag>
              <span class="meta-item message-id-meta">
                问答 ID：<span class="mono">#{{ current.messageId }}</span>
                <el-tooltip content="点击复制问答 ID" placement="top">
                  <el-button link type="primary" size="small" @click="copyMessageId(current)">复制 ID</el-button>
                </el-tooltip>
              </span>
              <el-button link type="primary" size="small" @click="openChatLog(current)">去问答日志查看</el-button>
              <span class="meta-item">提交人：{{ displayText(current.reporterName) }}</span>
              <span class="meta-item">提交时间：{{ displayText(current.createdAt) }}</span>
              <StatusBadge :exec-status="current.execStatus" />
              <el-tag v-if="hasExample(current)" type="success" size="small" effect="plain">
                已入范例库 #{{ current.exampleId }}
              </el-tag>
              <span v-if="current.resolvedBy !== null && current.resolvedBy !== ''" class="meta-item">
                处理人：{{ current.resolvedBy }}
              </span>
              <span v-if="current.resolvedAt !== null && current.resolvedAt !== ''" class="meta-item">
                处理时间：{{ current.resolvedAt }}
              </span>
            </div>

            <div class="scene-block">
              <div class="block-label">原问题</div>
              <div class="question-card">{{ displayText(current.question) }}</div>
            </div>

            <div class="user-note-card">
              <div class="user-note-head">
                <span class="user-note-title">用户指出的错处</span>
                <div v-if="safeList(current.issueTypes).length > 0" class="tag-list">
                  <el-tag
                    v-for="issueType in safeList(current.issueTypes)"
                    :key="issueType"
                    type="warning"
                    size="small"
                    effect="plain"
                  >
                    {{ issueType }}
                  </el-tag>
                </div>
                <span v-else class="muted">未选择问题类型</span>
              </div>
              <p class="user-note-text">{{ displayText(current.userNote) }}</p>
            </div>

            <div class="scene-block">
              <div class="block-label-row">
                <span class="block-label">当时生成的 SQL</span>
                <el-button link type="primary" size="small" :icon="CopyDocument" @click="copyCurrentSql">
                  复制格式化 SQL
                </el-button>
              </div>
              <pre class="sql-block mono">{{ displayText(current.generatedSql) }}</pre>
            </div>

            <div class="scene-block">
              <div class="block-label">用到的表</div>
              <div v-if="safeList(current.tablesUsed).length > 0" class="tag-list">
                <el-tag
                  v-for="tableName in safeList(current.tablesUsed)"
                  :key="tableName"
                  size="small"
                  effect="plain"
                >
                  {{ tableName }}
                </el-tag>
              </div>
              <span v-else class="muted">—</span>
            </div>

            <div v-if="current.execError !== null && current.execError !== ''" class="scene-block">
              <div class="block-label">执行错误</div>
              <pre class="exec-error-block mono">{{ current.execError }}</pre>
            </div>
          </section>

          <!-- 2. 快捷去补知识 -->
          <section class="drawer-section quick-section">
            <div class="section-title">补充知识库（新标签页打开，不打断当前审查）</div>
            <div class="quick-buttons">
              <el-button
                v-for="link in QUICK_LINKS"
                :key="link.path"
                size="small"
                plain
                @click="openQuickLink(link.path)"
              >
                {{ link.label }}
              </el-button>
            </div>
          </section>

          <!-- 3. 处理与沉淀范例 -->
          <section class="drawer-section">
            <div class="section-title">处理与沉淀范例</div>
            <el-form label-position="top" class="review-form">
              <el-form-item label="处理归因">
                <el-checkbox-group v-model="drawer.resolutionTypes" class="resolution-group">
                  <el-checkbox
                    v-for="resolutionType in RESOLUTION_TYPE_OPTIONS"
                    :key="resolutionType"
                    :value="resolutionType"
                    border
                    size="small"
                  >
                    {{ resolutionType }}
                  </el-checkbox>
                </el-checkbox-group>
              </el-form-item>
              <el-form-item label="处理备注">
                <el-input
                  v-model="drawer.resolutionNote"
                  type="textarea"
                  :rows="2"
                  maxlength="2000"
                  show-word-limit
                  placeholder="记录本次补了什么表/字段/枚举/口径"
                />
              </el-form-item>
              <el-form-item label="修正后的正确 SQL">
                <el-input
                  v-model="drawer.correctedSql"
                  type="textarea"
                  :rows="6"
                  class="mono-textarea"
                  placeholder="可选：粘贴已在 Navicat 中验证通过的正确 SQL，禁止使用 SELECT *"
                />
                <div v-if="drawer.correctedSql.trim() !== '' && !hasExample(current)" class="form-hint">
                  可勾选下方同步写入范例库
                </div>
              </el-form-item>
              <el-form-item>
                <el-checkbox v-model="drawer.saveToExample">{{ exampleToggleLabel }}</el-checkbox>
              </el-form-item>
              <div v-if="drawer.saveToExample" class="example-fields">
                <el-form-item label="范例问题描述" required>
                  <el-input
                    v-model="drawer.exampleQuestion"
                    type="textarea"
                    :rows="2"
                    maxlength="500"
                    show-word-limit
                    placeholder="默认使用用户原问题，可修改为更清晰的描述"
                  />
                </el-form-item>
                <el-form-item label="业务域">
                  <el-select v-model="drawer.exampleDomain" class="domain-select" clearable placeholder="可选，例如：电费">
                    <el-option
                      v-for="domain in EXAMPLE_DOMAIN_OPTIONS"
                      :key="domain"
                      :label="domain"
                      :value="domain"
                    />
                  </el-select>
                </el-form-item>
              </div>
            </el-form>
          </section>
        </div>
      </template>

      <template #footer>
        <div v-if="hasCurrent" class="drawer-footer">
          <template v-if="current.status === 'PENDING'">
            <div class="footer-left">
              <el-button
                :loading="drawer.action === 'IGNORE'"
                :disabled="drawer.action !== ''"
                @click="runAction('IGNORE')"
              >
                忽略此问题
              </el-button>
              <el-button
                type="danger"
                plain
                :icon="Delete"
                :loading="drawer.action === 'DELETE'"
                :disabled="drawer.action !== ''"
                @click="runAction('DELETE')"
              >
                删除
              </el-button>
            </div>
            <div class="footer-right">
              <el-button
                :loading="drawer.action === 'SAVE_NOTES'"
                :disabled="drawer.action !== ''"
                @click="runAction('SAVE_NOTES')"
              >
                暂存备注
              </el-button>
              <el-button
                type="primary"
                :loading="drawer.action === 'RESOLVE'"
                :disabled="drawer.action !== ''"
                @click="runAction('RESOLVE')"
              >
                标记已处理
              </el-button>
            </div>
          </template>
          <template v-else>
            <div class="footer-left">
              <el-button
                :icon="RefreshLeft"
                :loading="drawer.action === 'REOPEN'"
                :disabled="drawer.action !== ''"
                @click="runAction('REOPEN')"
              >
                重新打开为待处理
              </el-button>
              <el-button
                type="danger"
                plain
                :icon="Delete"
                :loading="drawer.action === 'DELETE'"
                :disabled="drawer.action !== ''"
                @click="runAction('DELETE')"
              >
                删除
              </el-button>
            </div>
            <div class="footer-right">
              <el-button
                type="primary"
                :loading="drawer.action === 'SAVE'"
                :disabled="drawer.action !== ''"
                @click="runAction('SAVE')"
              >
                保存修改
              </el-button>
            </div>
          </template>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.kb-tag {
  margin-top: 8px;
}

.pending-alert {
  margin-bottom: 14px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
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

.filter-select {
  width: 150px;
}

.filter-input {
  flex: 1 1 240px;
  max-width: 340px;
}

.muted {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.ellipsis-text {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: middle;
}

.user-note-cell {
  color: var(--sqlgen-text-secondary);
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.reporter-cell {
  display: flex;
  flex-direction: column;
  line-height: 1.5;
}

.reporter-name {
  font-size: 12px;
  color: var(--sqlgen-text-secondary);
}

.time-text {
  font-size: 11px;
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

/* ---------- 审查抽屉 ---------- */
.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}

.drawer-section {
  padding: 12px 14px;
  background: #fafbfc;
  border: 1px solid var(--sqlgen-border);
  border-radius: 8px;
}

.section-title {
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--sqlgen-text);
}

.scene-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.meta-item {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.message-id-meta {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.scene-block {
  margin-top: 12px;
}

.block-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.block-label {
  margin-bottom: 4px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.block-label-row .block-label {
  margin-bottom: 0;
}

.question-card {
  padding: 12px 14px;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--sqlgen-text);
  background: #fff;
  border: 1px solid var(--sqlgen-border);
  border-radius: 10px;
  white-space: pre-wrap;
  word-break: break-word;
}

.user-note-card {
  margin-top: 12px;
  padding: 12px 14px;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 10px;
}

.user-note-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
}

.user-note-title {
  font-size: 12.5px;
  font-weight: 600;
  color: #b45309;
}

.user-note-text {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--sqlgen-text);
  white-space: pre-wrap;
  word-break: break-word;
}

.sql-block {
  margin: 0;
  padding: 12px 14px;
  max-height: 260px;
  overflow: auto;
  font-size: 12.5px;
  line-height: 1.65;
  background: #f8fafc;
  border: 1px solid var(--sqlgen-border);
  border-radius: 10px;
  white-space: pre-wrap;
  word-break: break-all;
}

.exec-error-block {
  margin: 0;
  padding: 10px 12px;
  font-size: 12.5px;
  line-height: 1.6;
  color: #b91c1c;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 10px;
  white-space: pre-wrap;
  word-break: break-all;
}

.quick-section {
  background: var(--sqlgen-accent-soft);
  border-color: var(--sqlgen-accent-border);
}

.quick-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.review-form :deep(.el-form-item) {
  margin-bottom: 14px;
}

.resolution-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.resolution-group :deep(.el-checkbox) {
  margin-right: 0;
}

.mono-textarea :deep(textarea) {
  font-family: 'Cascadia Mono', Consolas, 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
}

.form-hint {
  margin-top: 6px;
  font-size: 12px;
  color: #b45309;
}

.example-fields {
  padding: 10px 12px 0;
  background: #fff;
  border: 1px dashed var(--sqlgen-border);
  border-radius: 6px;
}

.domain-select {
  width: 200px;
}

.drawer-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
}

.footer-left,
.footer-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.footer-right {
  margin-left: auto;
}
</style>
