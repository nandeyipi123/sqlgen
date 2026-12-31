<script setup lang="ts">
/**
 * 字段速查（前台，docs/04 §4）
 * 搜表 / 搜字段，点表看全部字段，可一键复制字段名。
 */
import { onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, Refresh, Search } from '@element-plus/icons-vue'

import { getDictTableColumns, getDictTables, getPublicSchemas, searchDictColumns } from '@/api/dict'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { DictColumn, DictColumnSearchItem, DictTable } from '@/api/types'
import { useKnowledgeStore } from '@/stores/knowledge'
import { copyText } from '@/utils/clipboard'
import { kbEmptyText, parseTableRef, tableBelongsToKb, type ParsedTableRef } from '@/utils/kb-filter'

const kb = useKnowledgeStore()
const keyword = ref('')
const commonOnly = ref(false)
const schemas = ref<string[]>([])
const selectedSchema = ref('')
const tables = ref<DictTable[]>([])
const columns = ref<DictColumnSearchItem[]>([])
const tablesLoading = ref(false)
const columnsLoading = ref(false)
const pending = ref(false)

let schemaSeq = 0
let tableSeq = 0
let columnSeq = 0

/** 表详情抽屉 */
const drawer = reactive({
  visible: false,
  loading: false,
  tableName: '',
  displayName: '',
  columns: [] as DictColumn[],
})

function displayNameText(name: string | null | undefined): string {
  if (name === null || name === undefined || name.trim() === '' || name === '-') return '未标注'
  return name
}

function handleError(error: unknown): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, '查询失败，请稍后重试'))
}

function tableRef(item: unknown): ParsedTableRef {
  return parseTableRef(item as { tableName: string; schemaName?: string; rawTableName?: string })
}

function currentSchemaParam(): string | undefined {
  const value = (selectedSchema.value ?? '').trim()
  return value !== '' ? value : undefined
}

async function loadSchemas(): Promise<void> {
  const seq = ++schemaSeq
  try {
    const list = await getPublicSchemas(kb.currentKbId)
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
    const result = await getDictTables(keyword.value.trim(), commonOnly.value, kb.currentKbId, currentSchemaParam())
    if (seq !== tableSeq) return
    tables.value = result.dsScoped
      ? result.list
      : result.list.filter((table) => tableBelongsToKb(table.tableName, kb.currentKbId))
    pending.value = false
  } catch (error) {
    if (seq !== tableSeq) return
    handleError(error)
  } finally {
    if (seq === tableSeq) tablesLoading.value = false
  }
}

async function loadColumns(): Promise<void> {
  const text = keyword.value.trim()
  if (text === '') {
    columns.value = []
    return
  }
  const seq = ++columnSeq
  columnsLoading.value = true
  try {
    const result = await searchDictColumns(text, 50, kb.currentKbId, currentSchemaParam())
    if (seq !== columnSeq) return
    columns.value = result.dsScoped
      ? result.list
      : result.list.filter((column) => tableBelongsToKb(column.tableName, kb.currentKbId))
    pending.value = false
  } catch (error) {
    if (seq !== columnSeq) return
    handleError(error)
  } finally {
    if (seq === columnSeq) columnsLoading.value = false
  }
}

async function handleSearch(): Promise<void> {
  await Promise.all([loadTables(), loadColumns()])
}

function handleReset(): void {
  keyword.value = ''
  commonOnly.value = false
  selectedSchema.value = ''
  columns.value = []
  void loadTables()
}

async function openTable(table: DictTable): Promise<void> {
  drawer.visible = true
  drawer.loading = true
  drawer.tableName = table.tableName
  drawer.displayName = table.displayName
  drawer.columns = []
  try {
    const result = await getDictTableColumns(table.tableName, kb.currentKbId)
    drawer.displayName = result.displayName !== '' ? result.displayName : table.displayName
    drawer.columns = result.columns
  } catch (error) {
    handleError(error)
  } finally {
    drawer.loading = false
  }
}

async function copyColumnName(columnName: string): Promise<void> {
  const copied = await copyText(columnName)
  if (copied) {
    ElMessage.success('字段名已复制')
  } else {
    ElMessage.error('复制失败，请手动选中复制')
  }
}

watch(
  () => kb.currentKbId,
  () => {
    selectedSchema.value = ''
    schemas.value = []
    drawer.visible = false
    void loadSchemas()
    void handleSearch()
  },
)

onMounted(async () => {
  void kb.load()
  await Promise.all([loadSchemas(), loadTables()])
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">字段速查</h2>
        <p class="page-subtitle">按拼音字段名或中文名搜索表与字段，避免写 SQL 时记错字段。</p>
        <el-tag class="kb-tag" size="small" type="info" effect="plain">业务系统：{{ kb.kbName(kb.currentKbId) }}</el-tag>
      </div>
      <el-button :icon="Refresh" :loading="tablesLoading" @click="handleSearch">刷新</el-button>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口开发中"
      description="字段速查接口尚未上线，页面已按 docs/04 §4 契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never" class="search-card">
      <div class="search-bar">
        <el-select
          v-if="schemas.length > 1"
          v-model="selectedSchema"
          class="schema-select"
          size="large"
          clearable
          value-on-clear=""
          placeholder="所属库：全部库"
          @change="handleSearch"
        >
          <el-option label="全部库" value="" />
          <el-option v-for="schema in schemas" :key="schema" :label="schema" :value="schema" />
        </el-select>
        <el-input
          v-model="keyword"
          class="search-input"
          size="large"
          clearable
          placeholder="搜索表名 / 表中文名 / 字段名 / 字段中文名，例如：客户、khbh、欠费"
          :prefix-icon="Search"
          @keydown.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-checkbox v-model="commonOnly" @change="handleSearch">只看常用表</el-checkbox>
        <el-button type="primary" size="large" :loading="tablesLoading || columnsLoading" @click="handleSearch">
          搜索
        </el-button>
        <el-button size="large" @click="handleReset">重置</el-button>
      </div>
    </el-card>

    <!-- 表搜索结果 -->
    <section class="result-section">
      <div class="section-header">
        <h3 class="section-title">表 <span class="section-count">{{ tables.length }}</span></h3>
        <span class="section-hint">点击表卡片查看全部字段</span>
      </div>

      <div v-if="!tablesLoading && tables.length === 0" class="empty-hint">
        {{ kbEmptyText(kb.kbName(kb.currentKbId), '表') }}，请确认顶部选择的业务系统是否正确。
      </div>
      <div v-loading="tablesLoading" class="table-grid">
        <el-card
          v-for="table in tables"
          :key="table.tableName"
          shadow="hover"
          class="table-card"
          @click="openTable(table)"
        >
          <div class="table-card-head">
            <span class="table-name mono" :title="table.tableName">{{ tableRef(table).rawTableName }}</span>
            <div class="table-card-tags">
              <el-tag
                v-if="tableRef(table).schemaName !== ''"
                size="small"
                type="info"
                effect="plain"
                class="schema-tag mono"
              >
                {{ tableRef(table).schemaName }}
              </el-tag>
              <el-tag v-if="table.isCommon" type="success" size="small" effect="plain">常用</el-tag>
            </div>
          </div>
          <div class="table-display-name">{{ displayNameText(table.displayName) }}</div>
          <div class="table-card-meta">
            <span>{{ table.columnCount }} 个字段</span>
            <span v-if="table.tableComment !== null" class="table-comment" :title="table.tableComment">
              {{ table.tableComment }}
            </span>
          </div>
        </el-card>
      </div>
    </section>

    <!-- 字段搜索结果（有搜索词才展示） -->
    <section v-if="keyword.trim() !== ''" class="result-section">
      <div class="section-header">
        <h3 class="section-title">字段 <span class="section-count">{{ columns.length }}</span></h3>
        <span class="section-hint">跨表搜索字段名与中文名，最多展示 50 条</span>
      </div>

      <el-card shadow="never">
        <el-table
        v-loading="columnsLoading"
        :data="columns"
        size="small"
        border
        class="field-table"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '字段')"
      >
          <el-table-column prop="tableName" label="所属表" min-width="230">
            <template #default="{ row }">
              <div class="column-table-cell">
                <el-tag
                  v-if="tableRef(row).schemaName !== ''"
                  size="small"
                  type="info"
                  effect="plain"
                  class="schema-tag mono"
                >
                  {{ tableRef(row).schemaName }}
                </el-tag>
                <span class="mono" :title="row.tableName">{{ tableRef(row).rawTableName }}</span>
                <span v-if="row.tableDisplayName" class="table-display-inline">{{ row.tableDisplayName }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="columnName" label="字段名" width="150">
            <template #default="{ row }">
              <span class="mono column-name">{{ row.columnName }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="columnDisplayName" label="中文名" min-width="160">
            <template #default="{ row }">{{ displayNameText(row.columnDisplayName) }}</template>
          </el-table-column>
          <el-table-column prop="dataType" label="类型" width="140">
            <template #default="{ row }">
              <span class="mono">{{ row.dataType }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="100" align="center">
            <template #default="{ row }">
              <el-button link type="primary" size="small" :icon="CopyDocument" @click="copyColumnName(row.columnName)">
                复制
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </section>

    <!-- 表详情抽屉 -->
    <el-drawer v-model="drawer.visible" size="720px" :title="`${drawer.tableName} · ${drawer.displayName}`">
      <div v-loading="drawer.loading" class="drawer-body">
        <el-table :data="drawer.columns" size="small" border empty-text="该表还没有字段字典">
          <el-table-column prop="columnName" label="字段名" width="150">
            <template #default="{ row }">
              <span class="mono column-name">{{ row.columnName }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="displayName" label="中文名" min-width="150">
            <template #default="{ row }">{{ displayNameText(row.displayName) }}</template>
          </el-table-column>
          <el-table-column prop="dataType" label="类型" width="140">
            <template #default="{ row }">
              <span class="mono">{{ row.dataType }}</span>
            </template>
          </el-table-column>
          <el-table-column label="枚举" min-width="220">
            <template #default="{ row }">
              <el-tooltip v-if="row.isEnum && row.enumPreview" :content="row.enumPreview" placement="top">
                <el-tag type="warning" size="small" effect="plain">枚举</el-tag>
              </el-tooltip>
              <span v-else-if="row.isEnum" class="muted">枚举</span>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="100" align="center">
            <template #default="{ row }">
              <el-button link type="primary" size="small" :icon="CopyDocument" @click="copyColumnName(row.columnName)">
                复制
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.pending-alert {
  margin-bottom: 16px;
}

.search-card {
  margin-bottom: 20px;
}

.search-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.schema-select {
  width: 190px;
  flex: 0 0 auto;
}

.search-input {
  flex: 1 1 380px;
  min-width: 240px;
}

.result-section {
  margin-bottom: 24px;
}

.section-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 10px;
}

.section-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
}

.section-count {
  margin-left: 6px;
  font-size: 13px;
  font-weight: 400;
  color: var(--sqlgen-text-muted);
}

.section-hint {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.kb-tag {
  margin-top: 8px;
}

.empty-hint {
  padding: 28px 16px;
  margin-bottom: 14px;
  font-size: 13px;
  color: var(--sqlgen-text-muted);
  text-align: center;
  background: var(--sqlgen-panel);
  border: 1px dashed var(--sqlgen-border);
  border-radius: 10px;
}

.table-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
  min-height: 80px;
}

.table-card {
  cursor: pointer;
}

.table-card:hover {
  border-color: var(--sqlgen-accent);
}

.table-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.table-name {
  min-width: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--sqlgen-accent);
  word-break: break-all;
}

.table-card-tags {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.schema-tag {
  font-size: 11px;
  line-height: 1.2;
}

.column-table-cell {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.table-display-name {
  margin-top: 6px;
  font-size: 13px;
  color: var(--sqlgen-text-secondary);
}

.table-card-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.table-card-meta > span:first-child {
  flex: 0 0 auto;
  white-space: nowrap;
}

.table-comment {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.grid-empty {
  grid-column: 1 / -1;
  padding: 24px 0;
}

.table-display-inline {
  margin-left: 6px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.column-name {
  font-weight: 600;
}

.muted {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.drawer-body {
  min-height: 200px;
}
</style>
