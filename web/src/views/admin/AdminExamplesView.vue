<script setup lang="ts">
/**
 * 范例库管理（docs/04 §5.5，M4）
 * few-shot 语料：甲方导入存量 SQL → AI/人工补问题描述 → 审核启用后参与同类问题检索。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MagicStick, Plus, Refresh, RefreshRight, Search, Upload } from '@element-plus/icons-vue'

import {
  aiDescribeExamples,
  createExample,
  deleteExample,
  getExampleList,
  importExamples,
  syncExampleTablePool,
  updateExample,
} from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { ExampleItem, ExampleRejectedItem } from '@/api/types'
import { EXAMPLE_DOMAIN_OPTIONS } from '@/constants/review'
import { useKnowledgeStore } from '@/stores/knowledge'
import { copyText } from '@/utils/clipboard'
import { kbEmptyText, sqlBelongsToKb } from '@/utils/kb-filter'
import { promptExampleTableChanges, promptMissingTables } from '@/utils/missing-tables'

const kb = useKnowledgeStore()
const router = useRouter()
const pending = ref(false)
const syncingPool = ref(false)
const loading = ref(false)
const saving = ref(false)
const importing = ref(false)
const aiLoading = ref(false)
const aiRowId = ref<number | null>(null)
const items = ref<ExampleItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(100)
let loadSeq = 0

const filters = reactive({
  keyword: '',
  domain: '',
  enabled: '' as '' | 'true' | 'false',
})

const importDialog = reactive({
  visible: false,
  sqlInput: '',
})

const formDialog = reactive({
  visible: false,
  isEdit: false,
  editId: 0,
  question: '',
  sqlText: '',
  domain: '其他',
  verified: false,
  enabled: true,
})

const parsedSqlTexts = computed<string[]>(() => splitSqlTexts(importDialog.sqlInput))

const domainOptions = computed<string[]>(() => {
  const seen = new Set<string>(EXAMPLE_DOMAIN_OPTIONS)
  const list = [...EXAMPLE_DOMAIN_OPTIONS]
  for (const item of items.value) {
    const d = item.domain?.trim()
    if (d && !seen.has(d)) {
      seen.add(d)
      list.push(d)
    }
  }
  const editing = formDialog.domain?.trim()
  if (editing && !seen.has(editing)) {
    list.push(editing)
  }
  return list
})

const sourceText = (source: string): string => {
  if (source === 'IMPORT') return '导入'
  if (source === 'GENERATED') return '生成'
  if (source === 'MANUAL') return '手写'
  return source
}

const sourceTagType = (source: string): 'info' | 'success' | 'warning' => {
  if (source === 'IMPORT') return 'info'
  if (source === 'GENERATED') return 'success'
  return 'warning'
}

function splitSqlTexts(input: string): string[] {
  const text = input.trim()
  if (text === '') return []
  // 优先按空行分隔；否则按行尾分号分隔
  const byBlankLine = text
    .split(/\r?\n\s*\r?\n/)
    .map((chunk) => chunk.trim())
    .filter((chunk) => chunk !== '')
  if (byBlankLine.length > 1) return byBlankLine
  return text
    .split(/;\s*(?:\r?\n|$)/)
    .map((chunk) => chunk.trim())
    .filter((chunk) => chunk !== '')
}

function handleError(error: unknown, action: string): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, `${action}失败，请稍后重试`))
}

async function loadList(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  try {
    const result = await getExampleList({
      keyword: filters.keyword.trim(),
      domain: filters.domain === '' ? undefined : filters.domain,
      enabled: filters.enabled === '' ? undefined : filters.enabled === 'true',
      dsId: kb.currentKbId,
      page: page.value,
      size: pageSize.value,
    })
    if (seq !== loadSeq) return
    items.value = result.dsScoped
      ? result.list
      : result.list.filter((item) => sqlBelongsToKb(item.sqlText, kb.currentKbId))
    total.value = result.dsScoped ? result.total : items.value.length
    pending.value = false
  } catch (error) {
    if (seq !== loadSeq) return
    handleError(error, '加载范例列表')
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function applyFilters(): void {
  page.value = 1
  void loadList()
}

function handlePageChange(nextPage: number): void {
  page.value = nextPage
  void loadList()
}

function handleSizeChange(nextSize: number): void {
  pageSize.value = nextSize
  page.value = 1
  void loadList()
}

function resetFilters(): void {
  filters.keyword = ''
  filters.domain = ''
  filters.enabled = ''
  page.value = 1
  void loadList()
}

// ---------------------------------------------------------------------------
// 新增 / 编辑
// ---------------------------------------------------------------------------

function openCreate(): void {
  formDialog.isEdit = false
  formDialog.editId = 0
  formDialog.question = ''
  formDialog.sqlText = ''
  formDialog.domain = '其他'
  formDialog.verified = false
  formDialog.enabled = true
  formDialog.visible = true
}

function openEdit(row: unknown): void {
  const item = row as ExampleItem
  formDialog.isEdit = true
  formDialog.editId = item.id
  formDialog.question = item.question
  formDialog.sqlText = item.sqlText
  formDialog.domain = item.domain ?? '其他'
  formDialog.verified = item.verified
  formDialog.enabled = item.enabled
  formDialog.visible = true
}

async function submitForm(): Promise<void> {
  if (formDialog.question.trim() === '') {
    ElMessage.warning('问题描述不能为空：请用运维人员的口气写')
    return
  }
  if (!formDialog.isEdit && formDialog.sqlText.trim() === '') {
    ElMessage.warning('SQL 不能为空')
    return
  }
  saving.value = true
  try {
    let changed: ExampleItem | null = null
    if (formDialog.isEdit) {
      // 编辑只提交允许修改的字段
      changed = await updateExample(formDialog.editId, {
        question: formDialog.question.trim(),
        domain: formDialog.domain,
        enabled: formDialog.enabled,
        verified: formDialog.verified,
      })
      ElMessage.success('范例已保存')
    } else {
      changed = await createExample(
        {
          question: formDialog.question.trim(),
          sqlText: formDialog.sqlText.trim(),
          domain: formDialog.domain,
          verified: formDialog.verified,
        },
        kb.currentKbId,
      )
      ElMessage.success('范例已新增')
    }
    formDialog.visible = false
    await loadList()
    // M29：自动入池 / 无字段 / 缺表统一提示（旧后端无新字段则不弹窗）
    if (changed !== null) {
      await promptExampleTableChanges(changed, () => router.push('/admin/datasource'))
    }
  } catch (error) {
    handleError(error, '保存范例')
  } finally {
    saving.value = false
  }
}

/** 启用开关：只提交 enabled */
async function toggleEnabled(row: unknown, value: boolean): Promise<void> {
  const item = row as ExampleItem
  try {
    const updated = await updateExample(item.id, { enabled: value })
    Object.assign(item, updated)
    if (typeof updated.enabled !== 'boolean') item.enabled = value
    ElMessage.success(value ? '已启用该范例' : '已停用该范例')
    // M29：启用时后端可能自动把引用表纳入核心池
    await promptExampleTableChanges(updated, () => router.push('/admin/datasource'))
  } catch (error) {
    item.enabled = !value
    handleError(error, '切换启用状态')
  }
}

async function removeItem(row: unknown): Promise<void> {
  const item = row as ExampleItem
  try {
    await ElMessageBox.confirm(
      `删除后该范例不再参与 few-shot 检索，确定删除吗？\n\n问题：${item.question !== '' ? item.question : '（待补描述）'}`,
      '删除范例',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    await deleteExample(item.id)
    ElMessage.success('已删除 1 条范例')
    await loadList()
  } catch (error) {
    handleError(error, '删除范例')
  }
}

// ---------------------------------------------------------------------------
// 批量导入
// ---------------------------------------------------------------------------

function openImport(): void {
  importDialog.sqlInput = ''
  importDialog.visible = true
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

/** 展示批量导入被拒绝的 SQL（M29，如 SELECT *）：条数 + 每条原因，可滚动 */
async function showRejectedItems(rejected: ExampleRejectedItem[]): Promise<void> {
  if (rejected.length === 0) return
  const rows = rejected
    .map((item, index) => {
      const sqlPreview = item.sqlText.trim().length > 0 ? item.sqlText.trim().slice(0, 160) : '（空 SQL）'
      return `<div style="margin:6px 0;line-height:1.5"><b>${index + 1}.</b> <span style="font-family:Consolas,monospace">${escapeHtml(sqlPreview)}</span><br><span style="color:#b45309">${escapeHtml(item.reason)}</span></div>`
    })
    .join('')
  try {
    await ElMessageBox.alert(
      `<div style="max-height:280px;overflow:auto">${rows}</div>`,
      `部分 SQL 未导入（${rejected.length} 条）`,
      { dangerouslyUseHTMLString: true, confirmButtonText: '知道了' },
    )
  } catch {
    // 关闭弹窗不影响导入结果
  }
}

async function submitImport(): Promise<void> {
  const sqlTexts = parsedSqlTexts.value
  if (sqlTexts.length === 0) {
    ElMessage.warning('请粘贴至少一条 SQL')
    return
  }
  importing.value = true
  try {
    const result = await importExamples(sqlTexts, kb.currentKbId)
    const importedCount = result.items.length
    const rejectedCount = result.rejected.length
    importDialog.visible = false
    const rejectedText = rejectedCount > 0 ? `；${rejectedCount} 条被拒绝` : ''
    const poolText = result.hasTablePoolInfo ? '；导入的案例默认停用，启用时会自动入池' : ''
    ElMessage.success(
      `成功导入 ${importedCount} 条 SQL${rejectedText}${poolText}；问题描述为空会标记「待补描述」，可点【AI 生成描述】补齐`,
    )
    if (rejectedCount > 0) await showRejectedItems(result.rejected)
    await loadList()
    // M29：导入默认停用，poolAdded 通常为空；noColumn/missing 仍要提示
    await promptExampleTableChanges(result, () => router.push('/admin/datasource'))
  } catch (error) {
    handleError(error, '批量导入 SQL')
  } finally {
    importing.value = false
  }
}

// ---------------------------------------------------------------------------
// 同步表池（M19）：先 dry-run 展示影响，确认后 apply
// ---------------------------------------------------------------------------

function formatTableNames(tables: string[]): string {
  if (tables.length === 0) return '无'
  const head = tables.slice(0, 10).join('、')
  return tables.length > 10 ? `${head} 等 ${tables.length} 张` : head
}

async function handleSyncPool(): Promise<void> {
  let dryRun: Awaited<ReturnType<typeof syncExampleTablePool>>
  try {
    dryRun = await syncExampleTablePool(kb.currentKbId, false)
  } catch (error) {
    handleError(error, '同步表池（预演）')
    return
  }
  if (!dryRun.available || dryRun.data === null) {
    ElMessage.warning('同步表池接口开发中，稍后再试')
    return
  }
  const preview = dryRun.data
  const addCount = preview.addCount ?? preview.addTables.length
  const addDetail = preview.addTables.length > 0 ? formatTableNames(preview.addTables) : '后端未返回新增明细'
  const escapeHtml = (text: string): string =>
    text.replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char] ?? char)
  const message = [
    '按当前范例重算表池：',
    `· 将纳入核心池：${addCount} 张（${escapeHtml(addDetail)}）`,
    `· 将移出核心池：${preview.removeTables.length} 张（${escapeHtml(formatTableNames(preview.removeTables))}）`,
    `· 范例引用但系统没有的表：${preview.missingTables.length} 张（${escapeHtml(formatTableNames(preview.missingTables))}）`,
    '',
    `当前核心池 ${preview.currentPoolCount} 张 → 同步后 ${preview.afterPoolCount} 张。`,
    '确认同步？',
  ].join('<br>')
  try {
    await ElMessageBox.confirm(message, '同步表池', {
      type: 'warning',
      confirmButtonText: '确认同步',
      cancelButtonText: '取消',
      dangerouslyUseHTMLString: true,
    })
  } catch {
    return
  }

  syncingPool.value = true
  try {
    const applied = await syncExampleTablePool(kb.currentKbId, true)
    if (!applied.available || applied.data === null) {
      ElMessage.warning('同步表池接口开发中，稍后再试')
      return
    }
    ElMessage.success(
      `同步完成：入池 ${applied.data.addCount ?? applied.data.addTables.length}、移出 ${applied.data.removeTables.length}`,
    )
    if (applied.data.missingTables.length > 0) {
      await promptMissingTables(applied.data.missingTables, () => router.push('/admin/datasource'))
    }
    await loadList()
  } catch (error) {
    handleError(error, '同步表池')
  } finally {
    syncingPool.value = false
  }
}

// ---------------------------------------------------------------------------
// AI 生成问题描述
// ---------------------------------------------------------------------------

function describeResultMessage(result: { updated: number; tokensUsed: number; failed?: number }): string {
  const failed = result.failed ?? 0
  return `已生成描述 ${result.updated} 条${failed > 0 ? `，失败 ${failed} 条` : ''}（消耗 ${result.tokensUsed.toLocaleString('zh-CN')} tokens）`
}

async function describeRow(row: unknown): Promise<void> {
  const item = row as ExampleItem
  aiRowId.value = item.id
  try {
    const result = await aiDescribeExamples([item.id], kb.currentKbId)
    ElMessage.success(describeResultMessage(result))
    await loadList()
  } catch (error) {
    handleError(error, 'AI 生成描述')
  } finally {
    aiRowId.value = null
  }
}

async function describePending(): Promise<void> {
  const pendingCount = items.value.filter((item) => item.question.trim() === '').length
  try {
    await ElMessageBox.confirm(
      `将调用大模型为缺少问题描述的范例生成描述${pendingCount > 0 ? `（当前列表中有 ${pendingCount} 条待补描述）` : ''}。\n该操作会消耗 token 额度，是否继续？`,
      'AI 批量生成问题描述',
      { type: 'warning', confirmButtonText: '开始生成', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  aiLoading.value = true
  try {
    const result = await aiDescribeExamples(undefined, kb.currentKbId)
    await ElMessageBox.alert(describeResultMessage(result), 'AI 生成完成', { confirmButtonText: '知道了' })
    await loadList()
  } catch (error) {
    handleError(error, 'AI 批量生成描述')
  } finally {
    aiLoading.value = false
  }
}

async function copySql(sql: string): Promise<void> {
  const copied = await copyText(sql)
  if (copied) ElMessage.success('SQL 已复制')
  else ElMessage.error('复制失败，请手动选中复制')
}

watch(
  () => kb.currentKbId,
  () => {
    page.value = 1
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
        <h2 class="page-title">范例库</h2>
        <p class="page-subtitle">把你们写过的 SQL 存进来，下次遇到同类问题，模型照着你们的写法生成。</p>
        <el-tag class="kb-tag" size="small" type="info" effect="plain">业务系统：{{ kb.kbName(kb.currentKbId) }}</el-tag>
      </div>
      <div class="header-actions">
        <el-button :icon="Refresh" :loading="loading" @click="loadList">刷新</el-button>
        <el-button :icon="RefreshRight" :loading="syncingPool" @click="handleSyncPool">同步表池</el-button>
        <el-button :icon="Upload" @click="openImport">批量导入</el-button>
        <el-button :icon="MagicStick" :loading="aiLoading" @click="describePending">AI 生成描述</el-button>
        <el-button type="primary" :icon="Plus" @click="openCreate">新增范例</el-button>
      </div>
    </div>

    <el-alert
      class="explain-banner"
      type="info"
      show-icon
      :closable="false"
      title="这个页面是干什么的？"
      description="范例库是 few-shot 语料：每次提问会检索 3 条相似范例一起交给模型。导入存量 SQL 并补好问题描述后，同类问题生成准确率会明显提升。"
    />

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口暂不可用"
      description="范例库接口开发中，页面已按 docs/04 §5.5 契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <el-input
          v-model="filters.keyword"
          class="filter-input"
          clearable
          :prefix-icon="Search"
          placeholder="搜索问题描述 / SQL"
          @keydown.enter="applyFilters"
          @clear="applyFilters"
        />
        <el-select v-model="filters.domain" placeholder="全部业务域" clearable class="filter-select" @change="applyFilters">
          <el-option v-for="domain in domainOptions" :key="domain" :label="domain" :value="domain" />
        </el-select>
        <el-select v-model="filters.enabled" placeholder="全部状态" clearable class="filter-select" @change="applyFilters">
          <el-option label="已启用" value="true" />
          <el-option label="已停用" value="false" />
        </el-select>
        <el-button type="primary" @click="applyFilters">筛选</el-button>
        <el-button @click="resetFilters">重置</el-button>
        <span class="count-hint">共 {{ total }} 条范例</span>
      </div>
    </el-card>

    <el-card shadow="never">
      <el-table
        v-loading="loading"
        :data="items"
        border
        size="small"
        row-key="id"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '范例')"
      >
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="sql-detail">
              <div class="sql-detail-head">
                <span>SQL 原文</span>
                <el-button link type="primary" size="small" @click="copySql(row.sqlText)">复制 SQL</el-button>
              </div>
              <pre class="sql-text">{{ row.sqlText }}</pre>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="问题描述" min-width="260">
          <template #default="{ row }">
            <span v-if="row.question !== ''" class="question">{{ row.question }}</span>
            <el-tag v-else type="warning" size="small" effect="plain">待补描述</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="业务域" width="110">
          <template #default="{ row }">
            <el-tag v-if="row.domain !== null && row.domain !== ''" size="small" effect="plain">{{ row.domain }}</el-tag>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="所属系统" width="140">
          <template #default="{ row }">
            <el-tag size="small" type="info" effect="plain">{{ kb.kbName(row.dsId ?? kb.currentKbId) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="90">
          <template #default="{ row }">
            <el-tag :type="sourceTagType(row.source)" size="small" effect="plain">{{ sourceText(row.source) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="已验证" width="90" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.verified" type="success" size="small" effect="plain">已验证</el-tag>
            <span v-else class="muted">未验证</span>
          </template>
        </el-table-column>
        <el-table-column label="启用" width="80" align="center">
          <template #default="{ row }">
            <el-switch :model-value="row.enabled" size="small" @change="(value) => toggleEnabled(row, Boolean(value))" />
          </template>
        </el-table-column>
        <el-table-column prop="usageCount" label="使用次数" width="90" align="center">
          <template #default="{ row }">
            <span class="usage">{{ row.usageCount }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" align="center" fixed="right">
          <template #default="{ row }">
            <el-button
              link
              type="primary"
              size="small"
              :loading="aiRowId === row.id"
              :disabled="aiLoading"
              @click="describeRow(row)"
            >
              AI 描述
            </el-button>
            <el-button link size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="removeItem(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div v-if="total > pageSize" class="pagination-wrap">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[50, 100, 200]"
          layout="total, sizes, prev, pager, next"
          small
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>

    <!-- 批量导入 -->
    <el-dialog v-model="importDialog.visible" title="批量导入 SQL" width="720px" :close-on-click-modal="false">
      <el-alert
        class="dialog-alert"
        type="info"
        show-icon
        :closable="false"
        title="怎么粘？"
        description="从 Navicat / 文本文件里复制多条 SQL，用分号或空行分隔后直接粘贴。导入后问题描述为空，会标记「待补描述」，可点【AI 生成描述】批量补齐。"
      />
      <el-input
        v-model="importDialog.sqlInput"
        type="textarea"
        :rows="10"
        class="sql-import-input"
        placeholder="SELECT ...;\n\nSELECT ...;"
      />
      <div class="import-count">
        已识别 <strong>{{ parsedSqlTexts.length }}</strong> 条 SQL
        <span v-if="parsedSqlTexts.length > 0" class="muted">（第一条：{{ parsedSqlTexts[0].slice(0, 40) }}…）</span>
      </div>
      <template #footer>
        <el-button @click="importDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="importing" :disabled="parsedSqlTexts.length === 0" @click="submitImport">
          导入 {{ parsedSqlTexts.length }} 条
        </el-button>
      </template>
    </el-dialog>

    <!-- 新增 / 编辑范例 -->
    <el-dialog
      v-model="formDialog.visible"
      :title="formDialog.isEdit ? '编辑范例' : '新增范例'"
      width="760px"
      :close-on-click-modal="false"
    >
      <el-form label-width="100px">
        <el-form-item label="问题描述" required>
          <el-input
            v-model="formDialog.question"
            type="textarea"
            :rows="2"
            maxlength="500"
            show-word-limit
            placeholder="用运维人员的口气写，如：上个月城东供电所的欠费客户清单"
          />
        </el-form-item>
        <el-form-item label="SQL" :required="!formDialog.isEdit">
          <el-input
            v-model="formDialog.sqlText"
            type="textarea"
            :rows="8"
            class="sql-import-input"
            :disabled="formDialog.isEdit"
            placeholder="SELECT ..."
          />
          <span v-if="formDialog.isEdit" class="form-hint">SQL 原文只读；如写错请删除后重新导入</span>
        </el-form-item>
        <el-form-item label="业务域">
          <el-select v-model="formDialog.domain" class="domain-select">
            <el-option v-for="domain in domainOptions" :key="domain" :label="domain" :value="domain" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="formDialog.enabled" active-text="启用" inactive-text="停用" />
          <el-switch v-model="formDialog.verified" class="verified-switch" active-text="已验证" inactive-text="未验证" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.explain-banner {
  margin-bottom: 14px;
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

.filter-input {
  flex: 1 1 300px;
  max-width: 420px;
}

.filter-select {
  width: 150px;
}

.kb-tag {
  margin-top: 8px;
}

.count-hint {
  margin-left: auto;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.question {
  font-size: 13px;
  line-height: 1.6;
}

.muted {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.usage {
  font-variant-numeric: tabular-nums;
}

.sql-detail {
  padding: 10px 16px;
  background: #f8fafc;
}

.sql-detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.sql-text {
  margin: 0;
  max-height: 260px;
  overflow: auto;
  font-family: 'Cascadia Mono', Consolas, 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
  color: var(--sqlgen-text-secondary);
}

.dialog-alert {
  margin-bottom: 12px;
}

.sql-import-input :deep(textarea) {
  font-family: 'Cascadia Mono', Consolas, 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
}

.import-count {
  margin-top: 8px;
  font-size: 13px;
}

.form-hint {
  margin-left: 8px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.domain-select {
  width: 200px;
}

.verified-switch {
  margin-left: 16px;
}

.pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}
</style>
