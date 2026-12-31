<script setup lang="ts">
/**
 * 口径字典管理（docs/04 §5.4，M4）
 * 甲方自己定义「欠费率怎么算」等业务口径；口径会注入模型 prompt，改完下次提问立即生效。
 */
import { onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CopyDocument, Plus, Refresh, Search } from '@element-plus/icons-vue'

import {
  createGlossary,
  deleteGlossary,
  getGlossaryListByScope,
  updateGlossary,
  type GlossaryScopeFilter,
} from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { GlossaryItem, GlossaryPayload } from '@/api/types'
import { useKnowledgeStore } from '@/stores/knowledge'
import { kbEmptyText } from '@/utils/kb-filter'
import { copyText } from '@/utils/clipboard'

const kb = useKnowledgeStore()
const pending = ref(false)
const loading = ref(false)
const saving = ref(false)
const keyword = ref('')
const scopeFilter = ref<GlossaryScopeFilter>('ds')
const items = ref<GlossaryItem[]>([])
const total = ref(0)
let loadSeq = 0

const dialog = reactive({
  visible: false,
  isEdit: false,
  editId: 0,
  /** 编辑原条目所属业务系统（all 视图下编辑时避免误改所属系统） */
  originalDsId: 0,
  /** 作用域：GLOBAL 全局 / KB 当前业务系统 */
  scope: 'KB' as 'GLOBAL' | 'KB',
  columns: {} as Record<string, string>,
  form: {
    term: '',
    synonyms: '',
    definition: '',
    sqlHint: '',
    relatedTables: '',
    enabled: true,
  } as GlossaryPayload,
})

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
    const result = await getGlossaryListByScope(scopeFilter.value, kb.currentKbId, keyword.value.trim())
    if (seq !== loadSeq) return
    items.value = result.list
    total.value = result.total
    pending.value = false
  } catch (error) {
    if (seq !== loadSeq) return
    handleError(error, '加载口径列表')
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function resetForm(): void {
  dialog.originalDsId = kb.currentKbId
  dialog.scope = 'KB'
  dialog.form = {
    term: '',
    synonyms: '',
    definition: '',
    sqlHint: '',
    relatedTables: '',
    enabled: true,
  }
}

function openCreate(): void {
  dialog.isEdit = false
  dialog.editId = 0
  resetForm()
  dialog.visible = true
}

function openEdit(row: unknown): void {
  const item = row as GlossaryItem
  dialog.isEdit = true
  dialog.editId = item.id
  dialog.originalDsId = typeof item.dsId === 'number' && item.dsId > 0 ? item.dsId : kb.currentKbId
  dialog.scope = item.dsId === 0 || item.scope === 'GLOBAL' ? 'GLOBAL' : 'KB'
  dialog.form = {
    term: item.term,
    synonyms: item.synonyms ?? '',
    definition: item.definition,
    sqlHint: item.sqlHint ?? '',
    relatedTables: item.relatedTables ?? '',
    enabled: item.enabled,
  }
  dialog.visible = true
}

function validate(): boolean {
  if (dialog.form.term.trim() === '') {
    ElMessage.warning('术语不能为空')
    return false
  }
  if (dialog.form.term.trim().length > 64) {
    ElMessage.warning('术语请控制在 64 字以内')
    return false
  }
  if (dialog.form.definition.trim() === '') {
    ElMessage.warning('定义不能为空：请用一句话说清这个指标怎么算')
    return false
  }
  return true
}

async function submitForm(): Promise<void> {
  if (!validate()) return
  saving.value = true
  const targetDsId = dialog.isEdit && dialog.originalDsId > 0 ? dialog.originalDsId : kb.currentKbId
  const payload: GlossaryPayload = {
    dsId: dialog.scope === 'GLOBAL' ? 0 : targetDsId,
    term: dialog.form.term.trim(),
    synonyms: dialog.form.synonyms.trim(),
    definition: dialog.form.definition.trim(),
    sqlHint: dialog.form.sqlHint.trim(),
    relatedTables: dialog.form.relatedTables.trim(),
    enabled: dialog.form.enabled,
  }
  try {
    if (dialog.isEdit) {
      await updateGlossary(dialog.editId, payload)
      ElMessage.success('口径已保存，下次提问立即生效')
    } else {
      await createGlossary(payload)
      ElMessage.success('口径已新增，下次提问立即生效')
    }
    dialog.visible = false
    await loadList()
  } catch (error) {
    handleError(error, '保存口径')
  } finally {
    saving.value = false
  }
}

/** 启用开关：只提交 enabled 字段 */
async function toggleEnabled(row: unknown, value: boolean): Promise<void> {
  const item = row as GlossaryItem
  try {
    const updated = await updateGlossary(item.id, { enabled: value })
    item.enabled = updated.enabled
    ElMessage.success(value ? '已启用该口径' : '已停用该口径')
  } catch (error) {
    item.enabled = !value
    handleError(error, '切换启用状态')
  }
}

async function removeItem(row: unknown): Promise<void> {
  const item = row as GlossaryItem
  try {
    await ElMessageBox.confirm(`删除后模型将不再遵守该口径，确定？\n\n术语：${item.term}`, '删除口径', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await deleteGlossary(item.id)
    ElMessage.success('已删除 1 条口径')
    await loadList()
  } catch (error) {
    handleError(error, '删除口径')
  }
}

async function copyHint(text: string): Promise<void> {
  const copied = await copyText(text)
  if (copied) ElMessage.success('SQL 片段已复制')
  else ElMessage.error('复制失败，请手动选中复制')
}

function resetSearch(): void {
  keyword.value = ''
  void loadList()
}

watch(
  () => kb.currentKbId,
  () => {
    void loadList()
  },
)

onMounted(() => {
  void kb.load()
  void loadList()
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">口径字典</h2>
        <p class="page-subtitle">把「欠费」「专变用户」「欠费率」这类业务说法定义清楚，模型按你的口径写 SQL。</p>
      </div>
      <div class="header-actions">
        <el-button :icon="Refresh" :loading="loading" @click="loadList">刷新</el-button>
        <el-button type="primary" :icon="Plus" @click="openCreate">新增口径</el-button>
      </div>
    </div>

    <el-alert
      class="explain-banner"
      type="info"
      show-icon
      :closable="false"
      title="这个页面是干什么的？"
      description="口径字典会随每次提问注入模型 prompt。修改后下次提问立即生效，无需重启。写得越具体，生成越准。"
    />

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口暂不可用"
      description="口径字典接口开发中，页面已按 docs/04 §5.4 契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never" class="search-card">
      <div class="search-bar">
        <el-radio-group v-model="scopeFilter" size="small" @change="loadList">
          <el-radio-button value="ds">本系统</el-radio-button>
          <el-radio-button value="global">全局</el-radio-button>
          <el-radio-button value="all">全部系统</el-radio-button>
        </el-radio-group>
        <el-input
          v-model="keyword"
          class="search-input"
          clearable
          :prefix-icon="Search"
          placeholder="搜索术语 / 同义词 / 定义 / 关联表，例如：欠费"
          @keydown.enter="loadList"
          @clear="loadList"
        />
        <el-button type="primary" @click="loadList">搜索</el-button>
        <el-button @click="resetSearch">重置</el-button>
        <el-tag size="small" type="info" effect="plain">当前系统：{{ kb.kbName(kb.currentKbId) }}</el-tag>
        <span class="count-hint">共 {{ total }} 条口径</span>
      </div>
    </el-card>

    <el-card shadow="never">
      <el-table
        v-loading="loading"
        :data="items"
        border
        size="small"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '口径')"
      >
        <el-table-column label="作用域" width="140" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.scope === 'GLOBAL' || row.dsId === 0 ? 'warning' : 'info'" effect="plain">
              {{ row.scope === 'GLOBAL' || row.dsId === 0 ? '全局' : kb.kbName(row.dsId ?? kb.currentKbId) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="term" label="术语" width="140">
          <template #default="{ row }">
            <span class="term">{{ row.term }}</span>
          </template>
        </el-table-column>
        <el-table-column label="同义词" width="180">
          <template #default="{ row }">
            <span class="muted">{{ row.synonyms !== null && row.synonyms !== '' ? row.synonyms : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="定义（模型会严格照此实现）" min-width="260">
          <template #default="{ row }">
            <el-tooltip v-if="row.definition.length > 60" :content="row.definition" placement="top">
              <span class="definition">{{ row.definition.slice(0, 60) }}…</span>
            </el-tooltip>
            <span v-else class="definition">{{ row.definition }}</span>
          </template>
        </el-table-column>
        <el-table-column label="SQL 片段" width="230">
          <template #default="{ row }">
            <div v-if="row.sqlHint !== null && row.sqlHint !== ''" class="sql-hint-cell">
              <code class="sql-hint">{{ row.sqlHint }}</code>
              <el-button link type="primary" size="small" :icon="CopyDocument" @click="copyHint(row.sqlHint)" />
            </div>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="关联表" width="140">
          <template #default="{ row }">
            <span class="mono muted">{{ row.relatedTables !== null && row.relatedTables !== '' ? row.relatedTables : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="启用" width="80" align="center">
          <template #default="{ row }">
            <el-switch :model-value="row.enabled" size="small" @change="(value) => toggleEnabled(row, Boolean(value))" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="removeItem(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增 / 编辑 -->
    <el-dialog
      v-model="dialog.visible"
      :title="dialog.isEdit ? '编辑口径' : '新增口径'"
      width="720px"
      :close-on-click-modal="false"
    >
      <el-form label-width="100px">
        <el-form-item label="术语" required>
          <el-input v-model="dialog.form.term" maxlength="64" show-word-limit placeholder="例如：欠费率" />
        </el-form-item>
        <el-form-item label="同义词">
          <el-input v-model="dialog.form.synonyms" placeholder="用户可能这样说：欠缴,欠费金额" />
        </el-form-item>
        <el-form-item label="定义" required>
          <el-input
            v-model="dialog.form.definition"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="用一句话说清这个指标怎么算，模型会严格照此实现。例如：欠费客户数占全部客户数的比例"
          />
        </el-form-item>
        <el-form-item label="SQL 片段">
          <el-input
            v-model="dialog.form.sqlHint"
            type="textarea"
            :rows="2"
            class="mono-input"
            placeholder="可选：给出对应字段或表达式，如 c_ysdf.qfje > 0"
          />
        </el-form-item>
        <el-form-item label="关联表">
          <el-input v-model="dialog.form.relatedTables" placeholder="可选：主要涉及哪些表，如 c_ysdf,c_khxx" />
        </el-form-item>
        <el-form-item label="作用域">
          <el-radio-group v-model="dialog.scope">
            <el-radio value="GLOBAL">全局（所有业务系统生效）</el-radio>
            <el-radio value="KB">本系统（仅 {{ kb.kbName(dialog.isEdit && dialog.originalDsId > 0 ? dialog.originalDsId : kb.currentKbId) }}）</el-radio>
          </el-radio-group>
          <span class="form-hint">全局口径对所有业务系统生效；本系统口径只在所选系统生效</span>
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="dialog.form.enabled" />
          <span class="form-hint">停用后模型不会再使用该口径</span>
        </el-form-item>
      </el-form>
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="保存后立即影响下一次提问"
        description="口径会写入提示词；如果发现生成结果与口径不一致，请先把定义写得更具体（字段、算法、范围）。"
      />
      <template #footer>
        <el-button @click="dialog.visible = false">取消</el-button>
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

.search-card {
  margin-bottom: 14px;
}

.search-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.search-input {
  flex: 1 1 380px;
  max-width: 520px;
}

.count-hint {
  margin-left: auto;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.term {
  font-weight: 600;
}

.definition {
  font-size: 13px;
  line-height: 1.6;
}

.muted {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.sql-hint-cell {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
}

.sql-hint {
  flex: 1 1 auto;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 2px 6px;
  font-size: 12px;
  color: var(--el-color-primary-dark-2);
  background: var(--sqlgen-accent-soft);
  border-radius: 4px;
}

.mono-input :deep(textarea) {
  font-family: 'Cascadia Mono', Consolas, 'Courier New', monospace;
  font-size: 12px;
  line-height: 1.6;
}

.form-hint {
  margin-left: 10px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}
</style>
