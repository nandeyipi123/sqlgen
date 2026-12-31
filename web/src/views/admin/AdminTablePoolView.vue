<script setup lang="ts">
/**
 * 表池管理（M5）
 * 多知识库场景下控制哪些表进入「核心表池」；池里的表才会被注入提示词，影响生成准确率与 token 成本。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Check, Minus, Refresh, Search } from '@element-plus/icons-vue'

import { getAdminDictTables, getAdminSchemas, updateDictTablePool } from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { AdminDictTable } from '@/api/types'
import InlineTableNameEdit from '@/components/InlineTableNameEdit.vue'
import { useKnowledgeStore } from '@/stores/knowledge'
import { kbEmptyText, parseTableRef, type ParsedTableRef } from '@/utils/kb-filter'

const PREFIX_OPTIONS = ['m_c', 'm_e', 'm_a', 'm_g', 'm_r']

const kb = useKnowledgeStore()
const pending = ref(false)
const loading = ref(false)
const tables = ref<AdminDictTable[]>([])
const schemas = ref<string[]>([])
const selectedSchema = ref('')
const keyword = ref('')
const prefix = ref('')
const updatingId = ref<number | null>(null)
const batchLoading = ref(false)
const selectedRows = ref<AdminDictTable[]>([])

let schemaSeq = 0
let tableSeq = 0

function tableRef(row: unknown): ParsedTableRef {
  return parseTableRef(row as Pick<AdminDictTable, 'tableName' | 'schemaName' | 'rawTableName'>)
}

const showSchemaColumn = computed<boolean>(
  () => schemas.value.length > 1 || tables.value.some((row) => tableRef(row).schemaName !== ''),
)

const filteredTables = computed<AdminDictTable[]>(() => {
  const text = keyword.value.trim().toLowerCase()
  return tables.value.filter((row) => {
    const parsed = tableRef(row)
    if (prefix.value !== '' && !parsed.rawTableName.toLowerCase().startsWith(prefix.value.toLowerCase())) {
      return false
    }
    if (text === '') return true
    return (
      row.tableName.toLowerCase().includes(text) ||
      parsed.rawTableName.toLowerCase().includes(text) ||
      parsed.schemaName.toLowerCase().includes(text) ||
      (row.businessName ?? '').toLowerCase().includes(text) ||
      (row.tableComment ?? '').toLowerCase().includes(text)
    )
  })
})

const poolCount = computed<number>(() => tables.value.filter((row) => row.poolStatus === 1).length)
const totalCount = computed<number>(() => tables.value.length)
const selectedIds = computed<number[]>(() => selectedRows.value.map((row) => row.id))

/** 来源标签中文化（SYNC 连库同步 / WAREHOUSE 数仓导入 / SQL·DDL 从 SQL/DDL 反推） */
const SOURCE_LABELS: Record<string, string> = {
  SYNC: '连库同步',
  WAREHOUSE: '数仓导入',
  SQL: 'SQL 反推',
  DDL: 'DDL 导入',
  'SQL+DDL': 'SQL+DDL',
  IMPORT: '导入',
  MANUAL: '人工',
}

function sourceLabel(source: string | null | undefined): string {
  if (source === null || source === undefined || source === '') return '—'
  return SOURCE_LABELS[source] ?? source
}

/** 表中文名更新后合并回当前列表（保持筛选/排序与其它列不变） */
function onTableNameUpdated(updated: AdminDictTable): void {
  const target = tables.value.find((item) => item.id === updated.id)
  if (target !== undefined) Object.assign(target, updated)
}

function handleError(error: unknown, action: string): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, `${action}失败，请稍后重试`))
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
  loading.value = true
  try {
    const schemaName = (selectedSchema.value ?? '').trim()
    const result = await getAdminDictTables({
      size: 1000,
      dsId: kb.currentKbId,
      schemaName: schemaName !== '' ? schemaName : undefined,
    })
    if (seq !== tableSeq) return
    tables.value = result.list
    selectedRows.value = []
    pending.value = false
  } catch (error) {
    if (seq !== tableSeq) return
    handleError(error, '加载表列表')
  } finally {
    if (seq === tableSeq) loading.value = false
  }
}

function togglePrefix(value: string): void {
  prefix.value = prefix.value === value ? '' : value
}

async function setPool(row: AdminDictTable, inPool: boolean): Promise<void> {
  if (!inPool) {
    try {
      await ElMessageBox.confirm(
        `移出后模型将看不到该表，相关问题会失败。\n\n确定把「${row.tableName}（${row.businessName ?? '未命名'}）」移出核心池吗？`,
        '移出核心池',
        { type: 'warning', confirmButtonText: '移出', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
  }
  updatingId.value = row.id
  try {
    const updated = await updateDictTablePool(row.id, inPool ? 1 : 0)
    row.poolStatus = updated.poolStatus
    ElMessage.success(inPool ? `已纳入核心池：${row.tableName}` : `已移出核心池：${row.tableName}`)
  } catch (error) {
    handleError(error, inPool ? '纳入核心池' : '移出核心池')
  } finally {
    updatingId.value = null
  }
}

/** 批量纳入 / 移出 */
async function batchSetPool(inPool: boolean): Promise<void> {
  const candidates = selectedRows.value.filter((row) => (row.poolStatus === 1) !== inPool)
  if (candidates.length === 0) {
    ElMessage.warning(inPool ? '选中的表都已在核心池中' : '选中的表都还不在核心池中')
    return
  }
  const actionLabel = inPool ? '纳入' : '移出'
  try {
    await ElMessageBox.confirm(
      `将把选中的 ${candidates.length} 张表${actionLabel}核心池（另有 ${selectedIds.value.length - candidates.length} 张无需处理）。\n${inPool ? '' : '移出后模型将看不到这些表，相关问题会失败。'}`,
      `批量${actionLabel}`,
      { type: 'warning', confirmButtonText: `批量${actionLabel}`, cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  batchLoading.value = true
  try {
    let updatedCount = 0
    for (const row of candidates) {
      const updated = await updateDictTablePool(row.id, inPool ? 1 : 0)
      row.poolStatus = updated.poolStatus
      updatedCount += 1
    }
    ElMessage.success(`已${actionLabel} ${updatedCount} 张，跳过 ${selectedIds.value.length - updatedCount} 张`)
    selectedRows.value = []
  } catch (error) {
    handleError(error, `批量${actionLabel}`)
  } finally {
    batchLoading.value = false
  }
}

function handleSelectionChange(rows: AdminDictTable[]): void {
  selectedRows.value = rows
}

watch(
  () => kb.currentKbId,
  () => {
    selectedSchema.value = ''
    schemas.value = []
    prefix.value = ''
    void loadSchemas()
    void loadTables()
  },
)

onMounted(async () => {
  void kb.load()
  await Promise.all([loadSchemas(), loadTables()])
})
</script>

<template>
  <div class="admin-full-page table-pool-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">表池管理</h2>
        <p class="page-subtitle">
          池里的表会被注入模型提示词：建议核心池保持 50~150 张高频业务表，兼顾找表准确率与 token 成本。
        </p>
      </div>
      <div class="header-actions">
        <el-tag size="small" type="info" effect="plain">业务系统：{{ kb.kbName(kb.currentKbId) }}</el-tag>
        <el-button :icon="Refresh" :loading="loading" @click="loadTables">刷新</el-button>
      </div>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口暂不可用"
      description="表池接口开发中，页面已按契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never" class="control-card">
      <div class="pool-summary">
        <div class="pool-stat">
          <span class="pool-stat-label">当前核心池</span>
          <span class="pool-stat-value">{{ poolCount }}</span>
          <span class="pool-stat-unit">/ {{ totalCount }} 张表</span>
        </div>
        <div class="pool-tip">
          <el-icon><Check /></el-icon>
          建议 50~150 张：覆盖高频业务表即可，太多反而稀释模型注意力
        </div>
        <div class="pool-actions">
          <el-button
            size="small"
            type="success"
            plain
            :disabled="selectedIds.length === 0 || batchLoading"
            :loading="batchLoading"
            @click="batchSetPool(true)"
          >
            批量纳入{{ selectedIds.length > 0 ? `（${selectedIds.length}）` : '' }}
          </el-button>
          <el-button size="small" type="danger" plain :disabled="selectedIds.length === 0 || batchLoading" @click="batchSetPool(false)">
            批量移出
          </el-button>
        </div>
      </div>

      <div class="control-divider" />

      <div class="filter-bar">
        <el-select
          v-if="schemas.length > 1"
          v-model="selectedSchema"
          class="schema-select"
          clearable
          value-on-clear=""
          placeholder="所属库：全部库"
          @change="loadTables"
        >
          <el-option label="全部库" value="" />
          <el-option v-for="schema in schemas" :key="schema" :label="schema" :value="schema" />
        </el-select>
        <el-input
          v-model="keyword"
          class="filter-input"
          clearable
          :prefix-icon="Search"
          placeholder="搜索表名 / 中文名 / 表注释"
        />
        <span class="prefix-label">前缀筛选</span>
        <div class="prefix-group">
          <el-button
            v-for="item in PREFIX_OPTIONS"
            :key="item"
            size="small"
            :type="prefix === item ? 'primary' : 'default'"
            :plain="prefix === item"
            @click="togglePrefix(item)"
          >
            {{ item }}*
          </el-button>
          <el-button v-if="prefix !== ''" size="small" :icon="Minus" @click="prefix = ''">清除</el-button>
        </div>
        <span class="count-hint">共筛选出 <strong>{{ filteredTables.length }}</strong> 张表</span>
      </div>
    </el-card>

    <div class="table-panel">
      <el-table
        v-loading="loading"
        :data="filteredTables"
        size="small"
        border
        row-key="id"
        height="100%"
        class="pool-table"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '表') + '，请确认顶部选择的业务系统是否正确'"
        @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" width="44" />
        <el-table-column v-if="showSchemaColumn" label="所属库" width="165">
          <template #default="{ row }">
            <el-tag
              v-if="tableRef(row).schemaName !== ''"
              size="small"
              type="info"
              effect="plain"
              class="mono"
            >
              {{ tableRef(row).schemaName }}
            </el-tag>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="表名" min-width="220">
          <template #default="{ row }">
            <span class="mono table-name" :title="row.tableName">
              {{ showSchemaColumn ? tableRef(row).rawTableName : row.tableName }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="中文名" min-width="260">
          <template #default="{ row }">
            <InlineTableNameEdit :table="row as AdminDictTable" @updated="onTableNameUpdated" />
          </template>
        </el-table-column>
        <el-table-column prop="columnCount" label="字段数" width="90" align="center" />
        <el-table-column label="核心池" width="110" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.poolStatus === 1" type="success" size="small" effect="plain">在池</el-tag>
            <el-tag v-else type="info" size="small" effect="plain">未纳入</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="130" align="center">
          <template #default="{ row }">
            <el-tooltip :content="row.source ?? '—'" placement="top">
              <el-tag size="small" effect="plain">{{ sourceLabel(row.source) }}</el-tag>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" align="center" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.poolStatus === 1"
              link
              type="danger"
              size="small"
              :loading="updatingId === row.id"
              @click="setPool(row as AdminDictTable, false)"
            >
              移出池
            </el-button>
            <el-button
              v-else
              link
              type="success"
              size="small"
              :loading="updatingId === row.id"
              @click="setPool(row as AdminDictTable, true)"
            >
              纳入池
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.table-pool-page {
  overflow: hidden;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.pending-alert {
  flex: 0 0 auto;
  margin-bottom: 14px;
}

.control-card {
  flex: 0 0 auto;
  margin-bottom: 16px;
}

.control-card :deep(.el-card__body) {
  padding: 14px 20px;
}

.pool-summary {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}

.pool-stat {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.pool-stat-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--sqlgen-text-secondary);
}

.pool-stat-value {
  font-size: 26px;
  font-weight: 700;
  line-height: 1;
  color: var(--sqlgen-accent);
  font-variant-numeric: tabular-nums;
}

.pool-stat-unit {
  font-size: 12.5px;
  color: var(--sqlgen-text-muted);
}

.pool-tip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  font-size: 12px;
  color: var(--sqlgen-text-secondary);
  background: var(--sqlgen-bg-subtle);
  border: 1px solid var(--sqlgen-border-subtle);
  border-radius: 999px;
}

.pool-actions {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.control-divider {
  height: 1px;
  margin: 12px 0;
  background: var(--sqlgen-border-subtle);
}

.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.schema-select {
  width: 190px;
}

.filter-input {
  width: 300px;
}

.prefix-label {
  margin-left: 4px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.prefix-group {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.count-hint {
  margin-left: auto;
  font-size: 12.5px;
  color: var(--sqlgen-text-muted);
}

.count-hint strong {
  color: var(--sqlgen-text);
  font-variant-numeric: tabular-nums;
}

.table-panel {
  flex: 1 1 auto;
  min-height: 260px;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: var(--sqlgen-radius-md);
  box-shadow: var(--sqlgen-shadow-xs);
  overflow: hidden;
}

.pool-table {
  width: 100%;
  height: 100%;
}

.table-name {
  font-weight: 600;
  color: var(--sqlgen-text);
}

.muted {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}
</style>
