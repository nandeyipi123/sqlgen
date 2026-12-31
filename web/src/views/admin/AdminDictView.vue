<script setup lang="ts">
/**
 * 字段字典审核页（M3 核心）
 * 左：表列表（待审数角标 + 表名搜索）；右：字段表格（批量通过/拒绝、行内改中文名、是否枚举、AI 生成草案）
 * 接口按 docs/04 §5.2，后端实际用 snake_case 参数，api 层已同时发送两种。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MagicStick, Refresh, Search } from '@element-plus/icons-vue'

import {
  aiSuggestDict,
  batchReviewColumns,
  getAdminDictColumns,
  getAdminDictTables,
  getAdminSchemas,
  updateAdminDictColumn,
} from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { AdminDictColumn, AdminDictTable, ReviewStatus } from '@/api/types'
import InlineTableNameEdit from '@/components/InlineTableNameEdit.vue'
import { useKnowledgeStore } from '@/stores/knowledge'
import { kbEmptyText, parseTableRef, type ParsedTableRef } from '@/utils/kb-filter'

type StatusFilter = 'all' | ReviewStatus

const kb = useKnowledgeStore()
const pending = ref(false)
const tables = ref<AdminDictTable[]>([])
const tablesLoading = ref(false)
const schemas = ref<string[]>([])
const selectedSchema = ref('')
const tableKeyword = ref('')
const selectedTable = ref<AdminDictTable | null>(null)

let schemaSeq = 0
let tableSeq = 0
let columnSeq = 0

const columns = ref<AdminDictColumn[]>([])
const columnsLoading = ref(false)
const statusFilter = ref<StatusFilter>('all')
const selectedRows = ref<AdminDictColumn[]>([])
const savingIds = ref<number[]>([])
const batchLoading = ref(false)
const aiLoading = ref(false)

/** 修改弹窗 */
const editDialog = reactive({
  visible: false,
  saving: false,
  rowId: 0,
  columnName: '',
  businessName: '',
  isEnum: false,
})

function tableRef(table: Pick<AdminDictTable, 'tableName' | 'schemaName' | 'rawTableName'>): ParsedTableRef {
  return parseTableRef(table)
}

const filteredTables = computed<AdminDictTable[]>(() => {
  const keyword = tableKeyword.value.trim().toLowerCase()
  if (keyword === '') return tables.value
  return tables.value.filter((item) => {
    const parsed = tableRef(item)
    return (
      item.tableName.toLowerCase().includes(keyword) ||
      parsed.rawTableName.toLowerCase().includes(keyword) ||
      parsed.schemaName.toLowerCase().includes(keyword) ||
      (item.businessName ?? '').toLowerCase().includes(keyword)
    )
  })
})

const pendingFieldTotal = computed<number>(() =>
  tables.value.reduce((sum, item) => sum + item.pendingCount, 0),
)

const statusOptions: Array<{ value: StatusFilter; label: string }> = [
  { value: 'all', label: '全部' },
  { value: 0, label: '待审' },
  { value: 1, label: '已通过' },
  { value: 2, label: '已拒绝' },
]

const STATUS_META: Record<ReviewStatus, { label: string; type: 'info' | 'success' | 'danger' | 'primary' }> = {
  0: { label: '待审', type: 'info' },
  1: { label: '已通过', type: 'success' },
  2: { label: '已拒绝', type: 'danger' },
  3: { label: '人工覆盖', type: 'primary' },
}

const selectedColumnIds = computed<number[]>(() => selectedRows.value.map((row) => row.id))

function handleError(error: unknown, action: string): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, `${action}失败，请稍后重试`))
}

/** el-table 插槽 row 在模板里是 DefaultRow，这里统一转成字段行类型 */
function asColumn(row: unknown): AdminDictColumn {
  return row as AdminDictColumn
}

/** 状态徽章配置（模板里 row 类型为 DefaultRow，经 asColumn 转换后使用） */
function statusMeta(row: unknown): { label: string; type: 'info' | 'success' | 'danger' | 'primary' } {
  return STATUS_META[asColumn(row).reviewStatus]
}

async function loadSchemas(): Promise<void> {
  const seq = ++schemaSeq
  try {
    const list = await getAdminSchemas(kb.currentKbId)
    if (seq !== schemaSeq) return
    schemas.value = list
  } catch {
    if (seq !== schemaSeq) return
    schemas.value = []
  }
}

async function loadTables(): Promise<void> {
  const seq = ++tableSeq
  tablesLoading.value = true
  try {
    const schemaName = (selectedSchema.value ?? '').trim()
    const result = await getAdminDictTables({
      size: 1000,
      dsId: kb.currentKbId,
      schemaName: schemaName !== '' ? schemaName : undefined,
    })
    if (seq !== tableSeq) return
    tables.value = result.list
    pending.value = false
    // 保持当前选中的表；表被删除/首次加载时选第一张
    const current = selectedTable.value
    const same = current === null ? undefined : result.list.find((item) => item.id === current.id)
    if (same !== undefined) {
      selectedTable.value = same
    } else if (result.list.length > 0) {
      selectedTable.value = result.list[0]
    } else {
      selectedTable.value = null
      columns.value = []
    }
  } catch (error) {
    if (seq !== tableSeq) return
    handleError(error, '加载表列表')
  } finally {
    if (seq === tableSeq) tablesLoading.value = false
  }
}

async function loadColumns(): Promise<void> {
  const table = selectedTable.value
  if (table === null) {
    columns.value = []
    return
  }
  const seq = ++columnSeq
  columnsLoading.value = true
  try {
    const parsed = tableRef(table)
    const fallbackSchema = (selectedSchema.value ?? '').trim()
    const effectiveSchema = parsed.schemaName !== '' ? parsed.schemaName : fallbackSchema
    const result = await getAdminDictColumns({
      tableName: table.tableName,
      schemaName: effectiveSchema !== '' ? effectiveSchema : undefined,
      reviewStatus: statusFilter.value === 'all' ? undefined : statusFilter.value,
      // M11 起不传 dsId 默认查示例库，必须带当前业务系统才能看到对应字段
      dsId: kb.currentKbId,
      size: 500,
    })
    if (seq !== columnSeq) return
    // 后端若忽略 table_name 过滤会返回全表字段，这里再兜底过滤一次
    const rows = result.list.filter(
      (row) => row.tableName === table.tableName || (parsed.rawTableName !== '' && row.tableName === parsed.rawTableName),
    )
    columns.value =
      statusFilter.value === 'all' ? rows : rows.filter((row) => row.reviewStatus === statusFilter.value)
    pending.value = false
  } catch (error) {
    if (seq !== columnSeq) return
    handleError(error, '加载字段列表')
  } finally {
    if (seq === columnSeq) columnsLoading.value = false
  }
}

async function refreshAll(): Promise<void> {
  await loadTables()
  await loadColumns()
}

async function onSchemaChange(): Promise<void> {
  selectedTable.value = null
  selectedRows.value = []
  columns.value = []
  await refreshAll()
}

async function selectTable(table: AdminDictTable): Promise<void> {
  if (selectedTable.value !== null && selectedTable.value.id === table.id) return
  selectedTable.value = table
  selectedRows.value = []
  await loadColumns()
}

/** 表中文名更新后同步左侧列表与右侧标题（不重新拉表/字段） */
function onTableNameUpdated(updated: AdminDictTable): void {
  const target = tables.value.find((item) => item.id === updated.id)
  if (target !== undefined) Object.assign(target, updated)
  if (selectedTable.value !== null && selectedTable.value.id === updated.id) {
    Object.assign(selectedTable.value, updated)
  }
}

async function changeStatusFilter(value: string | number | boolean | undefined): Promise<void> {
  const next: StatusFilter =
    value === 0 || value === 1 || value === 2 || value === 'all' ? value : 'all'
  statusFilter.value = next
  selectedRows.value = []
  await loadColumns()
}

function handleSelectionChange(rows: AdminDictColumn[]): void {
  selectedRows.value = rows
}

/**
 * 单行通过 / 拒绝
 * ⚠️ 只提交 reviewStatus（通过时若已有 AI 建议且未填中文名，则采用该建议一并提交，属于用户点击「通过」的明确意图）
 */
async function reviewRow(row: AdminDictColumn, reviewStatus: ReviewStatus): Promise<void> {
  savingIds.value = [...savingIds.value, row.id]
  try {
    const existingName = (row.businessName ?? '').trim()
    const aiSuggestion = (row.aiSuggest ?? '').trim()
    // 仅当通过、且用户没填过中文名、但有 AI 建议时，才采纳 AI 建议；绝不提交 null / 空串
    const adoptedName = existingName !== '' ? existingName : reviewStatus === 1 ? aiSuggestion : ''
    await updateAdminDictColumn(row.id, {
      reviewStatus,
      ...(adoptedName !== '' ? { businessName: adoptedName } : {}),
    })
    ElMessage.success(
      reviewStatus === 1
        ? `已通过${existingName === '' && adoptedName !== '' ? '（采用 AI 建议）' : ''}`
        : '已拒绝',
    )
    // 以服务端返回为准：重新拉取表格与表列表，不做本地乐观更新
    await refreshAll()
  } catch (error) {
    handleError(error, '更新审核状态')
  } finally {
    savingIds.value = savingIds.value.filter((id) => id !== row.id)
  }
}

/** 批量通过 / 拒绝：只提交 ids + reviewStatus，绝不上送 businessName / aiSuggest */
async function batchReview(reviewStatus: ReviewStatus): Promise<void> {
  const ids = selectedColumnIds.value
  if (ids.length === 0) {
    ElMessage.warning('请先勾选字段')
    return
  }
  const actionLabel = reviewStatus === 1 ? '通过' : '拒绝'
  try {
    await ElMessageBox.confirm(
      `确定对选中的 ${ids.length} 个字段执行【${actionLabel}】吗？\n该操作只修改审核状态，不会修改已填写的中文名。`,
      `批量${actionLabel}`,
      { type: 'warning', confirmButtonText: `批量${actionLabel}`, cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  batchLoading.value = true
  try {
    const result = await batchReviewColumns(ids, reviewStatus)
    ElMessage.success(`已${actionLabel} ${result.updated} 条，跳过 ${result.skipped ?? 0} 条`)
    selectedRows.value = []
    // 操作后重新拉取，显示服务端真实状态
    await refreshAll()
  } catch (error) {
    handleError(error, `批量${actionLabel}`)
  } finally {
    batchLoading.value = false
  }
}

/** 打开「改」弹窗 */
function openEditDialog(row: AdminDictColumn): void {
  editDialog.rowId = row.id
  editDialog.columnName = row.columnName
  editDialog.businessName = row.businessName ?? row.aiSuggest ?? ''
  editDialog.isEnum = row.isEnum
  editDialog.visible = true
}

async function submitEditDialog(): Promise<void> {
  const businessName = editDialog.businessName.trim()
  if (businessName === '') {
    ElMessage.warning('中文名不能为空；如需清除该字段的中文名，请点【拒绝】')
    return
  }
  editDialog.saving = true
  try {
    // 只提交明确修改的字段：中文名 + 是否枚举，状态置为人工覆盖
    await updateAdminDictColumn(editDialog.rowId, {
      businessName,
      isEnum: editDialog.isEnum,
      reviewStatus: 3,
    })
    editDialog.visible = false
    ElMessage.success('已保存（人工覆盖），列表已刷新')
    await refreshAll()
  } catch (error) {
    handleError(error, '保存修改')
  } finally {
    editDialog.saving = false
  }
}

/** AI 生成中文名草案 */
async function handleAiSuggest(): Promise<void> {
  const pendingTables = tables.value.filter((item) => item.pendingCount > 0).length
  try {
    await ElMessageBox.confirm(
      `将调用大模型为待审字段生成中文名草案（当前 ${pendingTables} 张表、${pendingFieldTotal.value} 个待审字段）。\n` +
        '该操作会消耗 token 额度，草案生成后仍需人工审核。是否继续？',
      'AI 生成中文名草案',
      { type: 'warning', confirmButtonText: '开始生成', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  aiLoading.value = true
  try {
    const result = await aiSuggestDict()
    await ElMessageBox.alert(
      `处理表：${result.tablesProcessed} 张\n更新字段：${result.fieldsUpdated} 个\n消耗 tokens：${result.tokensUsed.toLocaleString('zh-CN')}\n\n草案已写入「AI 建议」列，请人工审核后通过。`,
      'AI 草案生成完成',
      { confirmButtonText: '知道了' },
    )
    await refreshAll()
  } catch (error) {
    handleError(error, 'AI 生成草案')
  } finally {
    aiLoading.value = false
  }
}

watch(
  () => kb.currentKbId,
  async () => {
    selectedSchema.value = ''
    schemas.value = []
    selectedTable.value = null
    selectedRows.value = []
    columns.value = []
    await Promise.all([loadSchemas(), loadTables()])
    await loadColumns()
  },
)

onMounted(async () => {
  void kb.load()
  await Promise.all([loadSchemas(), loadTables()])
  await loadColumns()
})
</script>

<template>
  <div class="admin-full-page dict-review-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">字段字典审核</h2>
        <div class="toolbar-summary">
          <el-tag size="small" type="info" effect="plain">业务系统：{{ kb.kbName(kb.currentKbId) }}</el-tag>
          <span>共 <strong>{{ tables.length }}</strong> 张表</span>
          <el-divider direction="vertical" />
          <span>
            待审字段
            <strong class="pending-count">{{ pendingFieldTotal }}</strong>
            <span class="muted"> / {{ tables.reduce((sum, item) => sum + item.columnCount, 0) }}</span>
          </span>
        </div>
      </div>
      <div class="toolbar-actions">
        <el-button :icon="Refresh" :loading="tablesLoading || columnsLoading" @click="refreshAll">刷新</el-button>
        <el-button type="primary" :icon="MagicStick" :loading="aiLoading" @click="handleAiSuggest">
          AI 生成中文名草案
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口开发中"
      description="字段字典接口尚未上线，页面已按 docs/04 §5.2 契约实现，接口就绪后刷新即可。"
    />

    <div class="review-body">
      <!-- 左侧表列表 -->
      <aside class="table-panel">
        <div class="table-filters">
          <el-select
            v-if="schemas.length > 1"
            v-model="selectedSchema"
            size="small"
            clearable
            value-on-clear=""
            placeholder="所属库：全部库"
            class="table-schema-select"
            @change="onSchemaChange"
          >
            <el-option label="全部库" value="" />
            <el-option v-for="schema in schemas" :key="schema" :label="schema" :value="schema" />
          </el-select>
          <el-input
            v-model="tableKeyword"
            size="small"
            clearable
            placeholder="搜索表名 / 中文名"
            :prefix-icon="Search"
          />
        </div>
        <div v-if="!tablesLoading && filteredTables.length === 0" class="table-list-empty">
          {{ kbEmptyText(kb.kbName(kb.currentKbId), '表') }}，请确认顶部选择的业务系统是否正确。
        </div>
        <div v-loading="tablesLoading" class="table-list">
          <div
            v-for="table in filteredTables"
            :key="table.id"
            role="button"
            tabindex="0"
            class="table-item"
            :class="{ 'is-active': selectedTable !== null && selectedTable.id === table.id }"
            @click="selectTable(table)"
            @keydown.enter.prevent="selectTable(table)"
            @keydown.space.prevent="selectTable(table)"
          >
            <span class="table-item-main">
              <InlineTableNameEdit :table="table" @updated="onTableNameUpdated" />
            </span>
            <span class="table-item-code-row">
              <el-tag
                v-if="tableRef(table).schemaName !== ''"
                size="small"
                type="info"
                effect="plain"
                class="schema-badge mono"
              >
                {{ tableRef(table).schemaName }}
              </el-tag>
              <span class="table-item-code mono" :title="table.tableName">{{ tableRef(table).rawTableName }}</span>
            </span>
            <span class="table-item-badge">
              <el-tag v-if="table.pendingCount > 0" type="warning" size="small" effect="plain">
                待审 {{ table.pendingCount }}
              </el-tag>
              <el-tag v-else type="success" size="small" effect="plain">已审</el-tag>
              <span class="table-item-total">共 {{ table.columnCount }}</span>
            </span>
          </div>
          <el-empty v-if="!tablesLoading && filteredTables.length === 0" description="没有匹配的表" :image-size="60" />
        </div>
      </aside>

      <!-- 右侧字段表格 -->
      <section class="field-panel">
        <div class="field-header">
          <div class="field-title">
            <strong>{{ selectedTable !== null ? selectedTable.businessName ?? tableRef(selectedTable).rawTableName : '请选择表' }}</strong>
            <el-tag
              v-if="selectedTable !== null && tableRef(selectedTable).schemaName !== ''"
              size="small"
              type="info"
              effect="plain"
              class="mono"
            >
              {{ tableRef(selectedTable).schemaName }}
            </el-tag>
            <span v-if="selectedTable !== null" class="mono muted" :title="selectedTable.tableName">
              {{ tableRef(selectedTable).rawTableName }}
            </span>
            <span v-if="selectedTable !== null" class="muted">
              待审 {{ selectedTable.pendingCount }} / 共 {{ selectedTable.columnCount }}
            </span>
          </div>
          <div class="field-actions">
            <el-radio-group :model-value="statusFilter" size="small" @change="changeStatusFilter">
              <el-radio-button v-for="option in statusOptions" :key="option.label" :value="option.value">
                {{ option.label }}
              </el-radio-button>
            </el-radio-group>
            <el-divider direction="vertical" />
            <el-button
              size="small"
              type="success"
              plain
              :disabled="selectedRows.length === 0 || batchLoading"
              :loading="batchLoading"
              @click="batchReview(1)"
            >
              批量通过{{ selectedRows.length > 0 ? `（${selectedRows.length}）` : '' }}
            </el-button>
            <el-button
              size="small"
              type="danger"
              plain
              :disabled="selectedRows.length === 0 || batchLoading"
              @click="batchReview(2)"
            >
              批量拒绝
            </el-button>
          </div>
        </div>

        <el-table
          v-loading="columnsLoading"
          :data="columns"
          size="small"
          border
          row-key="id"
          :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '字段') + '；若刚切换业务系统，请确认顶部选择是否正确'"
          class="field-table"
          @selection-change="handleSelectionChange"
        >
          <el-table-column type="selection" width="42" reserve-selection />
          <el-table-column prop="columnName" label="字段名" width="190">
            <template #default="{ row }">
              <div class="column-name-wrap">
                <span class="mono column-code" :class="{ 'is-deprecated': row.isDeprecated }">{{ row.columnName }}</span>
                <el-tag v-if="row.isGenerated" type="info" size="small" effect="plain">生成列</el-tag>
                <el-tag v-if="row.isDeprecated" type="danger" size="small" effect="plain">已废弃</el-tag>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="dataType" label="类型" width="120">
            <template #default="{ row }">
              <span class="mono muted">{{ row.dataType }}</span>
            </template>
          </el-table-column>
          <el-table-column label="库内注释" width="130">
            <template #default="{ row }">
              <span :class="row.columnComment === null ? 'muted' : ''">{{ row.columnComment ?? '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="AI 建议" width="130">
            <template #default="{ row }">
              <span :class="row.aiSuggest === null ? 'muted' : 'ai-suggest'">{{ row.aiSuggest ?? '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="中文名" min-width="200">
            <template #default="{ row }">
              <div class="name-cell">
                <span v-if="row.businessName" class="name-text">{{ row.businessName }}</span>
                <span v-else class="muted">未填写</span>
                <el-button link type="primary" size="small" @click="openEditDialog(asColumn(row))">编辑</el-button>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="statusMeta(row).type" size="small" effect="light">
                {{ statusMeta(row).label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="枚举" width="80" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.isEnum" type="warning" size="small" effect="plain">枚举</el-tag>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="190" align="center" fixed="right">
            <template #default="{ row }">
              <el-button size="small" type="success" link :disabled="savingIds.includes(row.id)" @click="reviewRow(asColumn(row), 1)">
                通过
              </el-button>
              <el-button size="small" type="primary" link :disabled="savingIds.includes(row.id)" @click="openEditDialog(asColumn(row))">
                改
              </el-button>
              <el-button size="small" type="danger" link :disabled="savingIds.includes(row.id)" @click="reviewRow(asColumn(row), 2)">
                拒绝
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>

    <!-- 编辑弹窗（显式保存，不做自动保存） -->
    <el-dialog v-model="editDialog.visible" title="编辑字段" width="480px" :close-on-click-modal="false">
      <el-form label-width="80px">
        <el-form-item label="字段名">
          <span class="mono">{{ editDialog.columnName }}</span>
        </el-form-item>
        <el-form-item label="中文名" required>
          <el-input
            v-model="editDialog.businessName"
            maxlength="40"
            show-word-limit
            placeholder="请输入中文名（必填）"
          />
        </el-form-item>
        <el-form-item label="是否枚举">
          <el-switch v-model="editDialog.isEnum" />
        </el-form-item>
        <el-form-item label="保存后">
          <el-tag type="primary" size="small" effect="plain">人工覆盖（reviewStatus=3）</el-tag>
        </el-form-item>
      </el-form>
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="点击【保存】才会提交"
        description="只提交本次修改的字段；中文名为空时不允许保存。若需要清除该字段中文名，请点【拒绝】。"
      />
      <template #footer>
        <el-button @click="editDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="editDialog.saving" @click="submitEditDialog">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.dict-review-page {
  overflow: hidden;
}

.pending-alert {
  flex: 0 0 auto;
  margin-bottom: 14px;
}

.toolbar-summary {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  font-size: 13px;
  color: var(--sqlgen-text-secondary);
  flex-wrap: wrap;
}

.pending-count {
  color: var(--el-color-warning-dark-2);
  font-variant-numeric: tabular-nums;
}

.muted {
  color: var(--sqlgen-text-muted);
  font-size: 12px;
}

.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.review-body {
  flex: 1 1 auto;
  display: flex;
  gap: 16px;
  min-height: 0;
}

.table-panel {
  flex: 0 0 296px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: var(--sqlgen-radius-md);
  box-shadow: var(--sqlgen-shadow-xs);
  overflow: hidden;
}

.table-filters {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-bottom: 1px solid var(--sqlgen-border-subtle);
}

.table-schema-select {
  width: 100%;
}

.table-list-empty {
  padding: 20px 14px;
  font-size: 13px;
  color: var(--sqlgen-text-muted);
  text-align: center;
}

.table-list {
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 8px;
}

.table-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  padding: 9px 11px;
  margin-bottom: 4px;
  text-align: left;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}

.table-item:hover {
  background: var(--sqlgen-bg-subtle);
}

.table-item.is-active {
  background: var(--sqlgen-accent-soft);
  border-color: var(--sqlgen-accent-border);
}

.table-item-main {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.table-item-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--sqlgen-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table-item-code-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  flex-wrap: wrap;
}

.schema-badge {
  flex: 0 0 auto;
  font-size: 10.5px;
  height: 18px;
  padding: 0 5px;
  line-height: 16px;
}

.table-item-code {
  min-width: 0;
  font-size: 11px;
  color: var(--sqlgen-text-muted);
  word-break: break-all;
}

.table-item-badge {
  display: flex;
  align-items: center;
  gap: 6px;
}

.table-item-total {
  font-size: 11px;
  color: var(--sqlgen-text-muted);
}

.field-panel {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: var(--sqlgen-radius-md);
  box-shadow: var(--sqlgen-shadow-xs);
  overflow: hidden;
}

.field-header {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--sqlgen-border-subtle);
}

.field-title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 14px;
}

.field-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.field-table {
  flex: 1 1 auto;
  min-height: 0;
}

.column-code {
  font-weight: 600;
}

.column-code.is-deprecated {
  text-decoration: line-through;
  color: var(--sqlgen-text-muted);
}

.column-name-wrap {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}

.ai-suggest {
  color: var(--el-color-warning-dark-2);
}

.name-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.name-text {
  flex: 0 1 auto;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
