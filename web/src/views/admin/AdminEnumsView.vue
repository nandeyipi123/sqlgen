<script setup lang="ts">
/**
 * 枚举值管理（docs/04 §5.3，M4）
 * `01=居民` 这类编码映射，AI 只能给建议，最终由人确认；确认后注入提示词。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MagicStick, Refresh, Search, VideoPlay } from '@element-plus/icons-vue'

import {
  aiLabelEnums,
  batchReviewEnums,
  getAdminDictColumns,
  getCodes,
  getEnumList,
  getFieldCodes,
  sampleEnums,
  updateCode,
  updateEnum,
} from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import { useKnowledgeStore } from '@/stores/knowledge'
import { kbEmptyText, tableBelongsToKb } from '@/utils/kb-filter'
import type { AdminDictColumn, CodeItem, CodeTypeCount, EnumItem, FieldCodeValue } from '@/api/types'

interface EnumField {
  key: string
  tableName: string
  columnName: string
  displayName: string
  count: number
}

const pending = ref(false)
const loading = ref(false)
const kb = useKnowledgeStore()
const enumsLoading = ref(false)
const sampling = ref(false)
const aiLabeling = ref(false)
const batchLoading = ref(false)

const enumFields = ref<EnumField[]>([])
const fieldKeyword = ref('')
const selectedField = ref<EnumField | null>(null)
const enums = ref<EnumItem[]>([])
const selectedRows = ref<EnumItem[]>([])

/** 枚举浏览模式：按字段（demo 字段级枚举）/ 按代码类型（epmp 中央代码表） */
const mode = ref<'field' | 'code'>('field')

// ---- 按代码类型（m_p_code） ----
const codeTypes = ref<CodeTypeCount[]>([]),
  codeTypesLoading = ref(false)
const codeTypeKeyword = ref('')
const selectedCodeType = ref('')
const codeValues = ref<CodeItem[]>([])
const codeValuesLoading = ref(false)

// ---- 字段 → 代码类型映射 ----
const fieldCodeType = ref<string | null>(null)
const fieldSource = ref<string | null>(null)
const fieldCodes = ref<FieldCodeValue[]>([])
const fieldHint = ref('')
const fieldCodeLookupLoading = ref(false)
const fieldCodeLookupDone = ref(false)

const editDialog = reactive({
  visible: false,
  saving: false,
  id: 0,
  columnLabel: '',
  enumValue: '',
  enumLabel: '',
})

/** 中央代码表（code_dict）行内编辑：中文名 / 审核状态 */
const codeEditDialog = reactive({
  visible: false,
  saving: false,
  id: 0,
  codeType: '',
  codeValue: '',
  codeName: '',
  reviewStatus: 1,
})

const SOURCE_META: Record<string, { label: string; type: 'info' | 'success' | 'warning' | 'primary' }> = {
  MANUAL: { label: '人工', type: 'primary' },
  LLM: { label: 'AI', type: 'warning' },
  SAMPLE: { label: '采样', type: 'info' },
  INIT: { label: '初始', type: 'info' },
}

const STATUS_META: Record<number, { label: string; type: 'info' | 'success' | 'danger' | 'primary' }> = {
  0: { label: '待确认', type: 'info' },
  1: { label: '已确认', type: 'success' },
  2: { label: '已拒绝', type: 'danger' },
  3: { label: '人工覆盖', type: 'primary' },
}

const filteredFields = computed<EnumField[]>(() => {
  const keyword = fieldKeyword.value.trim().toLowerCase()
  if (keyword === '') return enumFields.value
  return enumFields.value.filter(
    (field) =>
      field.key.toLowerCase().includes(keyword) || field.displayName.toLowerCase().includes(keyword),
  )
})

const selectedIds = computed<number[]>(() => selectedRows.value.map((row) => row.id))

const filteredCodeTypes = computed<CodeTypeCount[]>(() => {
  const keyword = codeTypeKeyword.value.trim().toLowerCase()
  if (keyword === '') return codeTypes.value
  return codeTypes.value.filter((item) => item.codeType.toLowerCase().includes(keyword))
})

function statusMeta(status: number) {
  return STATUS_META[status] ?? { label: `状态 ${status}`, type: 'info' as const }
}

function sourceMeta(source: string) {
  return SOURCE_META[source] ?? { label: source, type: 'info' as const }
}

function handleError(error: unknown, action: string): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, `${action}失败，请稍后重试`))
}

/** 取当前知识库的全部字段（epmp 2473 个，需分页拉全） */
async function loadAllColumns(): Promise<AdminDictColumn[]> {
  const rows: AdminDictColumn[] = []
  let page = 1
  let dsScoped = true
  while (page <= 10) {
    const result = await getAdminDictColumns({ dsId: kb.currentKbId, page, size: 500 })
    rows.push(...result.list)
    if (rows.length >= result.total || result.list.length === 0) break
    page += 1
  }
  // 后端尚不认识 dsId 时降级返回的是默认库字段，这里按表名前缀兜底
  if (rows.length > 0) {
    const hasOtherDs = rows.some((row) => !tableBelongsToKb(row.tableName, kb.currentKbId))
    if (hasOtherDs) dsScoped = false
  }
  return dsScoped ? rows : rows.filter((row) => tableBelongsToKb(row.tableName, kb.currentKbId))
}

/** 枚举字段来自字段字典 is_enum=1；枚举条数来自已配置枚举分组统计 */
async function loadFields(): Promise<void> {
  loading.value = true
  try {
    const [columns, enumsResult] = await Promise.all([loadAllColumns(), getEnumList({ dsId: kb.currentKbId })])
    const countMap = new Map<string, number>()
    for (const item of enumsResult.list) {
      const key = `${item.tableName}.${item.columnName}`
      countMap.set(key, (countMap.get(key) ?? 0) + 1)
    }
    const seen = new Set<string>()
    const fields: EnumField[] = []
    for (const column of columns) {
      if (!column.isEnum) continue
      const key = `${column.tableName}.${column.columnName}`
      if (seen.has(key)) continue
      seen.add(key)
      fields.push({
        key,
        tableName: column.tableName,
        columnName: column.columnName,
        displayName: (column.businessName ?? column.aiSuggest ?? '').trim(),
        count: countMap.get(key) ?? 0,
      })
    }
    fields.sort((a, b) => a.key.localeCompare(b.key))
    enumFields.value = fields
    pending.value = false

    // 保持当前选中的字段；首次加载选第一个
    const current = selectedField.value
    const same = current === null ? undefined : fields.find((field) => field.key === current.key)
    if (same !== undefined) {
      selectedField.value = same
    } else if (fields.length > 0) {
      selectedField.value = fields[0]
      if (kb.currentKbId === 2) {
        fieldCodeType.value = null
        fieldCodeLookupDone.value = false
        await lookupFieldCodeType()
      } else {
        await loadEnums()
      }
    } else {
      selectedField.value = null
      enums.value = []
    }
  } catch (error) {
    handleError(error, '加载枚举字段')
  } finally {
    loading.value = false
  }
}

async function loadEnums(): Promise<void> {
  const field = selectedField.value
  if (field === null) {
    enums.value = []
    return
  }
  enumsLoading.value = true
  try {
    const result = await getEnumList({
      tableName: field.tableName,
      columnName: field.columnName,
      dsId: kb.currentKbId,
    })
    enums.value = result.list
    selectedRows.value = []
  } catch (error) {
    handleError(error, '加载枚举值')
  } finally {
    enumsLoading.value = false
  }
}

async function selectField(field: EnumField): Promise<void> {
  if (selectedField.value !== null && selectedField.value.key === field.key) return
  selectedField.value = field
  enums.value = []
  fieldCodeType.value = null
  fieldSource.value = null
  fieldCodes.value = []
  fieldHint.value = ''
  fieldCodeLookupDone.value = false
  if (kb.currentKbId === 2) {
    await lookupFieldCodeType()
  } else {
    await loadEnums()
  }
}

/** 字段映射完成后加载对应代码类型的值 */
async function loadCodeValuesForType(codeType: string): Promise<void> {
  codeValuesLoading.value = true
  try {
    const result = await getCodes({ dsId: kb.currentKbId, codeType, page: 1, size: 500 })
    codeValues.value = result.list
  } catch (error) {
    handleError(error, '加载代码值')
  } finally {
    codeValuesLoading.value = false
  }
}

/** 查询字段对应的 code_type 与枚举值（M13 field-codes） */
async function lookupFieldCodeType(): Promise<void> {
  const field = selectedField.value
  if (field === null) return
  fieldCodeLookupLoading.value = true
  try {
    const result = await getFieldCodes(kb.currentKbId, field.tableName, field.columnName)
    fieldCodeType.value = result.codeType
    fieldSource.value = result.source
    fieldCodes.value = result.list
    fieldHint.value = result.hint ?? ''
  } catch (error) {
    handleError(error, '解析字段枚举')
  } finally {
    fieldCodeLookupDone.value = true
    fieldCodeLookupLoading.value = false
  }
}

/** 按代码类型浏览：加载 codeTypes + 第一类取值 */
async function loadCodeTypeBrowser(): Promise<void> {
  codeTypesLoading.value = true
  try {
    const result = await getCodes({ dsId: kb.currentKbId, page: 1, size: 1 })
    codeTypes.value = result.codeTypes
    if (codeTypes.value.length === 0) {
      selectedCodeType.value = ''
      codeValues.value = []
      return
    }
    const exists = codeTypes.value.some((item) => item.codeType === selectedCodeType.value)
    if (!exists) selectedCodeType.value = codeTypes.value[0].codeType
    await loadCodeValues()
  } catch (error) {
    handleError(error, '加载代码类型')
  } finally {
    codeTypesLoading.value = false
  }
}

async function loadCodeValues(): Promise<void> {
  if (selectedCodeType.value === '') {
    codeValues.value = []
    return
  }
  await loadCodeValuesForType(selectedCodeType.value)
}

async function selectCodeType(item: CodeTypeCount): Promise<void> {
  if (selectedCodeType.value === item.codeType) return
  selectedCodeType.value = item.codeType
  await loadCodeValues()
}

async function handleModeChange(value: string | number | boolean | undefined): Promise<void> {
  if (value === 'code') {
    await loadCodeTypeBrowser()
  } else if (kb.currentKbId === 2) {
    await lookupFieldCodeType()
  } else {
    await loadEnums()
  }
}

async function refreshCurrent(): Promise<void> {
  if (mode.value === 'code') {
    await loadCodeTypeBrowser()
    return
  }
  await loadFields()
  if (selectedField.value !== null) {
    if (kb.currentKbId === 2) await lookupFieldCodeType()
    else await loadEnums()
  }
}

/** 采样最新取值 */
async function handleSample(): Promise<void> {
  const field = selectedField.value
  if (field === null) return
  sampling.value = true
  try {
    const result = await sampleEnums(field.tableName, field.columnName)
    const extra = result.reason !== null && result.reason !== '' ? `（${result.reason}）` : ''
    ElMessage.success(
      result.skipped
        ? `采样完成：没有新增取值，已有值已跳过${extra}`
        : `采样完成：新增 ${result.sampled} 条取值${extra}`,
    )
    await loadFields()
    await loadEnums()
  } catch (error) {
    handleError(error, '采样枚举取值')
  } finally {
    sampling.value = false
  }
}

/** AI 标注含义（结果需人工核对后确认） */
async function handleAiLabel(): Promise<void> {
  const field = selectedField.value
  if (field === null) return
  try {
    await ElMessageBox.confirm(
      `将调用大模型为「${field.key}」的枚举值标注中文含义，会消耗 token 额度，标注结果需人工核对。是否继续？`,
      'AI 标注枚举含义',
      { type: 'warning', confirmButtonText: '开始标注', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  aiLabeling.value = true
  try {
    const result = await aiLabelEnums(field.tableName, field.columnName)
    await ElMessageBox.alert(
      `AI 已建议 ${result.updated} 条${result.blank > 0 ? `，${result.blank} 条未能识别` : ''}\n消耗 tokens：${result.tokensUsed}\n\nAI 建议仅供参考，请核对后点【确认含义】。`,
      'AI 标注完成',
      { confirmButtonText: '知道了' },
    )
    await loadFields()
    await loadEnums()
  } catch (error) {
    handleError(error, 'AI 标注含义')
  } finally {
    aiLabeling.value = false
  }
}

/** 编辑单条含义：显式保存 */
function openEdit(row: unknown): void {
  const item = row as EnumItem
  editDialog.id = item.id
  editDialog.columnLabel = selectedField.value?.key ?? `${item.tableName}.${item.columnName}`
  editDialog.enumValue = item.enumValue
  editDialog.enumLabel = item.enumLabel ?? ''
  editDialog.visible = true
}

async function submitEdit(): Promise<void> {
  const label = editDialog.enumLabel.trim()
  if (label === '') {
    ElMessage.warning('中文含义不能为空；如需拒绝该取值，请点【拒绝】')
    return
  }
  editDialog.saving = true
  try {
    await updateEnum(editDialog.id, { enumLabel: label, reviewStatus: 1 })
    editDialog.visible = false
    ElMessage.success('已保存并确认该枚举含义')
    await loadEnums()
    await loadFields()
  } catch (error) {
    handleError(error, '保存枚举含义')
  } finally {
    editDialog.saving = false
  }
}

function openCodeEdit(row: unknown): void {
  const item = row as CodeItem
  codeEditDialog.id = item.id
  codeEditDialog.codeType = item.codeType
  codeEditDialog.codeValue = item.codeValue
  codeEditDialog.codeName = item.codeName
  codeEditDialog.reviewStatus = item.reviewStatus
  codeEditDialog.visible = true
}

async function submitCodeEdit(): Promise<void> {
  const codeName = codeEditDialog.codeName.trim()
  if (codeName === '') {
    ElMessage.warning('中文名不能为空')
    return
  }
  codeEditDialog.saving = true
  try {
    const updated = await updateCode(codeEditDialog.id, {
      codeName,
      reviewStatus: codeEditDialog.reviewStatus,
    })
    const target = codeValues.value.find((item) => item.id === codeEditDialog.id)
    if (target !== undefined) {
      target.codeName = updated.codeName
      target.reviewStatus = updated.reviewStatus
    }
    codeEditDialog.visible = false
    ElMessage.success('枚举已保存')
  } catch (error) {
    if (isApiNotFound(error)) {
      ElMessage.warning('枚举编辑接口开发中，稍后再试')
    } else {
      ElMessage.error(toErrorMessage(error, '保存枚举失败，请稍后重试'))
    }
  } finally {
    codeEditDialog.saving = false
  }
}

/** 批量确认 / 拒绝 */
async function batchReview(reviewStatus: 1 | 2): Promise<void> {
  const ids = selectedIds.value
  if (ids.length === 0) {
    ElMessage.warning('请先勾选枚举值')
    return
  }
  const actionLabel = reviewStatus === 1 ? '确认' : '拒绝'
  try {
    await ElMessageBox.confirm(
      `确定对选中的 ${ids.length} 条枚举值执行【${actionLabel}】吗？该操作只修改审核状态，不会修改取值。`,
      `批量${actionLabel}`,
      { type: 'warning', confirmButtonText: `批量${actionLabel}`, cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  batchLoading.value = true
  try {
    const result = await batchReviewEnums(ids, reviewStatus)
    ElMessage.success(`已${actionLabel} ${result.updated} 条，跳过 ${result.skipped ?? 0} 条`)
    selectedRows.value = []
    await loadEnums()
    await loadFields()
  } catch (error) {
    handleError(error, `批量${actionLabel}`)
  } finally {
    batchLoading.value = false
  }
}

function handleSelectionChange(rows: EnumItem[]): void {
  selectedRows.value = rows
}

watch(
  () => kb.currentKbId,
  async () => {
    selectedField.value = null
    enums.value = []
    codeValues.value = []
    codeTypes.value = []
    selectedCodeType.value = ''
    fieldCodeType.value = null
    fieldSource.value = null
    fieldCodes.value = []
    fieldHint.value = ''
    fieldCodeLookupDone.value = false
    if (mode.value === 'code') {
      await loadCodeTypeBrowser()
    } else {
      await loadFields()
    }
  },
)

onMounted(async () => {
  void kb.load()
  await loadFields()
})
</script>

<template>
  <div class="enums-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">枚举值</h2>
        <p class="page-subtitle">把 01/02/03 翻译成「居民/商业/大工业」，模型才知道编码背后的业务含义。</p>
        <el-tag class="kb-tag" size="small" type="info" effect="plain">知识库：{{ kb.kbName(kb.currentKbId) }}</el-tag>
      </div>
      <div class="header-actions">
        <el-radio-group v-model="mode" size="small" @change="handleModeChange">
          <el-radio-button value="field">按字段</el-radio-button>
          <el-radio-button value="code">按代码类型</el-radio-button>
        </el-radio-group>
        <el-button :icon="Refresh" :loading="loading || codeTypesLoading" @click="refreshCurrent">刷新</el-button>
      </div>
    </div>

    <el-alert
      class="explain-banner"
      type="info"
      show-icon
      :closable="false"
      title="这个页面是干什么的？"
      description="枚举字段的取值（如供电所 YC/CN、客户状态 01/02/03）只有确认中文含义后才会注入提示词，模型才能正确翻译业务说法。"
    />

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口暂不可用"
      description="枚举接口开发中，页面已按 docs/04 §5.3 契约实现，接口就绪后刷新即可。"
    />

    <div v-if="mode === 'field'" class="enums-body">
      <!-- 左侧枚举字段列表 -->
      <aside class="field-panel">
        <el-input
          v-model="fieldKeyword"
          size="small"
          clearable
          :prefix-icon="Search"
          placeholder="搜索 表.字段 / 中文名"
          class="field-search"
        />
        <div v-loading="loading" class="field-list">
          <button
            v-for="field in filteredFields"
            :key="field.key"
            type="button"
            class="field-item"
            :class="{ 'is-active': selectedField !== null && selectedField.key === field.key }"
            @click="selectField(field)"
          >
            <span class="field-main">
              <span class="field-code mono">{{ field.key }}</span>
              <span class="field-name">{{ field.displayName !== '' ? field.displayName : '未标注中文名' }}</span>
            </span>
            <el-tag v-if="kb.currentKbId === 2" type="info" size="small" effect="plain">代码表</el-tag>
            <el-tag v-else :type="field.count > 0 ? 'success' : 'info'" size="small" effect="plain">
              {{ field.count }} 条
            </el-tag>
          </button>
          <el-empty
            v-if="!loading && filteredFields.length === 0"
            :description="kbEmptyText(kb.kbName(kb.currentKbId), '枚举字段')"
            :image-size="56"
          />
        </div>
      </aside>

      <!-- 右侧枚举值（demo：字段级枚举） -->
      <section v-if="kb.currentKbId === 1" class="value-panel">
        <div class="value-header">
          <div class="value-title">
            <strong class="mono">{{ selectedField !== null ? selectedField.key : '请选择枚举字段' }}</strong>
            <span v-if="selectedField !== null && selectedField.displayName !== ''" class="muted">
              {{ selectedField.displayName }}
            </span>
          </div>
          <div class="value-actions">
            <el-button
              size="small"
              :icon="VideoPlay"
              :loading="sampling"
              :disabled="selectedField === null"
              @click="handleSample"
            >
              采样最新取值
            </el-button>
            <el-button
              size="small"
              type="warning"
              plain
              :icon="MagicStick"
              :loading="aiLabeling"
              :disabled="selectedField === null"
              @click="handleAiLabel"
            >
              AI 标注含义
            </el-button>
            <el-divider direction="vertical" />
            <el-button
              size="small"
              type="success"
              plain
              :disabled="selectedIds.length === 0 || batchLoading"
              :loading="batchLoading"
              @click="batchReview(1)"
            >
              批量确认{{ selectedIds.length > 0 ? `（${selectedIds.length}）` : '' }}
            </el-button>
            <el-button
              size="small"
              type="danger"
              plain
              :disabled="selectedIds.length === 0 || batchLoading"
              @click="batchReview(2)"
            >
              批量拒绝
            </el-button>
          </div>
        </div>

        <el-alert
          class="ai-hint"
          type="warning"
          show-icon
          :closable="false"
          title="AI 建议仅供参考，请核对后确认"
          description="AI 对枚举编码的猜测可能出错；确认后的含义才会注入提示词。"
        />

        <el-table
          v-loading="enumsLoading"
          :data="enums"
          size="small"
          border
          row-key="id"
          :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '枚举值') + '；可点【采样最新取值】'"
          class="enum-table"
          @selection-change="handleSelectionChange"
        >
          <el-table-column type="selection" width="42" />
          <el-table-column label="值" width="120">
            <template #default="{ row }">
              <span class="mono enum-value">{{ row.enumValue }}</span>
            </template>
          </el-table-column>
          <el-table-column label="中文含义" min-width="220">
            <template #default="{ row }">
              <div class="label-cell">
                <span v-if="row.enumLabel !== null && row.enumLabel !== ''">{{ row.enumLabel }}</span>
                <span v-else class="muted">未标注</span>
                <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="来源" width="90" align="center">
            <template #default="{ row }">
              <el-tag :type="sourceMeta(row.labelSource).type" size="small" effect="plain">
                {{ sourceMeta(row.labelSource).label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="审核状态" width="110" align="center">
            <template #default="{ row }">
              <el-tag :type="statusMeta(row.reviewStatus).type" size="small" effect="light">
                {{ statusMeta(row.reviewStatus).label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="行数" width="100" align="right">
            <template #default="{ row }">
              <span class="mono muted">{{ row.rowCount !== null ? row.rowCount : '—' }}</span>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <!-- 右侧枚举值（epmp：中央代码表 m_p_code，按 code_type 组织） -->
      <section v-else class="value-panel">
        <div class="value-header">
          <div class="value-title">
            <strong class="mono">{{ selectedField !== null ? selectedField.key : '请选择枚举字段' }}</strong>
            <span v-if="selectedField !== null && selectedField.displayName !== ''" class="muted">{{ selectedField.displayName }}</span>
          </div>
          <div class="value-actions">
            <el-button size="small" :loading="fieldCodeLookupLoading" :disabled="selectedField === null" @click="lookupFieldCodeType">
              查询代码类型
            </el-button>
            <el-button size="small" type="primary" plain @click="mode = 'code'; loadCodeTypeBrowser()">
              按代码类型浏览
            </el-button>
          </div>
        </div>

        <div class="code-explain">
          <div class="code-explain-title">营销库枚举来自中央代码表 m_p_code</div>
          <div class="code-explain-desc">选择左侧字段即可查看对应代码值；也可按代码类型浏览全部 52 类。</div>
        </div>

        <div v-if="fieldCodeLookupLoading" v-loading="true" class="code-empty">正在解析字段枚举值…</div>
        <template v-else-if="fieldCodeType !== null || fieldCodes.length > 0">
          <div class="code-type-line">
            <template v-if="fieldCodeType !== null">
              代码类型：<el-tag size="small" effect="plain">{{ fieldCodeType }}</el-tag>
            </template>
            <el-tag v-if="fieldSource !== null" size="small" type="info" effect="plain">{{ fieldSource }}</el-tag>
            <span>共 {{ fieldCodes.length }} 个值</span>
          </div>
          <el-table
            :data="fieldCodes"
            size="small"
            border
            row-key="value"
            :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '枚举值')"
          >
            <el-table-column label="值" width="140">
              <template #default="{ row }"><span class="mono">{{ row.value }}</span></template>
            </el-table-column>
            <el-table-column prop="name" label="中文名" min-width="240" />
          </el-table>
        </template>
        <el-alert
          v-else-if="fieldHint !== ''"
          class="field-hint"
          type="info"
          show-icon
          :closable="false"
          :title="fieldHint"
        />
        <el-empty
          v-else
          :description="fieldCodeLookupDone ? '该字段没有可展示的枚举值' : '选择左侧枚举字段查看枚举值'"
          :image-size="72"
        />
      </section>
    </div>

    <!-- 按代码类型浏览（epmp 中央代码表） -->
    <div v-else class="enums-body">
      <aside class="field-panel">
        <el-input
          v-model="codeTypeKeyword"
          size="small"
          clearable
          :prefix-icon="Search"
          placeholder="搜索代码类型，如 volt / status"
          class="field-search"
        />
        <div v-loading="codeTypesLoading" class="field-list">
          <button
            v-for="item in filteredCodeTypes"
            :key="item.codeType"
            type="button"
            class="field-item"
            :class="{ 'is-active': selectedCodeType === item.codeType }"
            @click="selectCodeType(item)"
          >
            <span class="field-main">
              <span class="field-code mono">{{ item.codeType }}</span>
              <span class="field-name">{{ item.count }} 个代码值</span>
            </span>
            <el-tag size="small" effect="plain">{{ item.count }}</el-tag>
          </button>
          <el-empty
            v-if="!codeTypesLoading && filteredCodeTypes.length === 0"
            :description="kbEmptyText(kb.kbName(kb.currentKbId), '代码类型')"
            :image-size="56"
          />
        </div>
      </aside>

      <section class="value-panel">
        <div class="value-header">
          <div class="value-title">
            <strong class="mono">{{ selectedCodeType !== '' ? selectedCodeType : '请选择代码类型' }}</strong>
            <span class="muted">中央代码表（m_p_code）</span>
          </div>
          <div class="value-actions">
            <el-button size="small" :icon="Refresh" :loading="codeValuesLoading" @click="loadCodeValues">刷新</el-button>
          </div>
        </div>

        <el-alert
          class="ai-hint"
          type="info"
          show-icon
          :closable="false"
          title="代码类型的所有取值"
          description="营销库的枚举按 code_type 组织，选择左侧类型即可查看全部代码值。"
        />

        <el-table
          v-loading="codeValuesLoading"
          :data="codeValues"
          size="small"
          border
          row-key="id"
          :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '代码值')"
        >
          <el-table-column label="值" width="140">
            <template #default="{ row }"><span class="mono">{{ row.codeValue }}</span></template>
          </el-table-column>
          <el-table-column prop="codeName" label="中文名" min-width="240" />
          <el-table-column label="父值" width="120">
            <template #default="{ row }"><span class="mono muted">{{ row.parentValue ?? '—' }}</span></template>
          </el-table-column>
          <el-table-column label="来源" width="120">
            <template #default="{ row }"><el-tag size="small" effect="plain">{{ row.source }}</el-tag></template>
          </el-table-column>
          <el-table-column label="审核状态" width="110" align="center">
            <template #default="{ row }">
              <el-tag :type="statusMeta(row.reviewStatus).type" size="small" effect="light">
                {{ statusMeta(row.reviewStatus).label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="80" align="center" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openCodeEdit(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>

    <!-- 编辑中央代码表枚举（M15） -->
    <el-dialog v-model="codeEditDialog.visible" title="编辑枚举（代码表）" width="480px" :close-on-click-modal="false">
      <el-form label-width="90px">
        <el-form-item label="代码类型">
          <span class="mono">{{ codeEditDialog.codeType }}</span>
        </el-form-item>
        <el-form-item label="值">
          <span class="mono">{{ codeEditDialog.codeValue }}</span>
        </el-form-item>
        <el-form-item label="中文名" required>
          <el-input v-model="codeEditDialog.codeName" maxlength="60" show-word-limit placeholder="例如：交流10kV" />
        </el-form-item>
        <el-form-item label="审核状态">
          <el-radio-group v-model="codeEditDialog.reviewStatus">
            <el-radio :value="1">已确认</el-radio>
            <el-radio :value="0">待确认</el-radio>
            <el-radio :value="2">已拒绝</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <el-alert
        type="info"
        show-icon
        :closable="false"
        title="保存后立即写入代码字典"
        description="中文名会参与提示词中的枚举翻译；审核状态用于标记是否已人工确认。"
      />
      <template #footer>
        <el-button @click="codeEditDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="codeEditDialog.saving" @click="submitCodeEdit">保存</el-button>
      </template>
    </el-dialog>

    <!-- 编辑枚举含义 -->
    <el-dialog v-model="editDialog.visible" title="编辑枚举含义" width="460px" :close-on-click-modal="false">
      <el-form label-width="90px">
        <el-form-item label="枚举字段">
          <span class="mono">{{ editDialog.columnLabel }}</span>
        </el-form-item>
        <el-form-item label="枚举值">
          <span class="mono">{{ editDialog.enumValue }}</span>
        </el-form-item>
        <el-form-item label="中文含义" required>
          <el-input v-model="editDialog.enumLabel" maxlength="40" show-word-limit placeholder="例如：城东供电所" />
        </el-form-item>
        <el-form-item label="保存后">
          <el-tag type="success" size="small" effect="plain">已确认（reviewStatus=1）</el-tag>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="editDialog.saving" @click="submitEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.kb-tag {
  margin-top: 8px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.code-type-line {
  margin-bottom: 10px;
  font-size: 13px;
  color: var(--sqlgen-text-secondary);
}

.code-empty {
  padding: 40px 0;
  font-size: 13px;
  color: var(--sqlgen-text-muted);
  text-align: center;
}

.field-hint {
  margin-top: 4px;
}

.enums-page {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  padding: 16px 20px 20px;
}

.explain-banner {
  flex: 0 0 auto;
  margin-bottom: 12px;
}

.pending-alert {
  flex: 0 0 auto;
  margin-bottom: 12px;
}

.enums-body {
  flex: 1 1 auto;
  display: flex;
  gap: 16px;
  min-height: 0;
}

.field-panel {
  flex: 0 0 300px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: 8px;
  overflow: hidden;
}

.field-search {
  padding: 10px;
  border-bottom: 1px solid var(--sqlgen-border);
}

.field-list {
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 6px;
}

.field-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  padding: 9px 10px;
  margin-bottom: 4px;
  text-align: left;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.12s;
}

.field-item:hover {
  background: #f4f6f9;
}

.field-item.is-active {
  background: var(--sqlgen-accent-soft);
  border-color: #c7d8f2;
}

.field-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.field-code {
  font-size: 12px;
  font-weight: 600;
  color: var(--sqlgen-accent);
}

.field-name {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.value-panel {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: 8px;
  overflow: hidden;
}

.value-header {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--sqlgen-border);
}

.value-title {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.value-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.ai-hint {
  margin: 10px 14px 0;
}

.value-panel .ai-hint {
  margin-bottom: 12px;
}

.enum-table {
  flex: 1 1 auto;
  min-height: 0;
  margin-top: 10px;
}

.enum-value {
  font-weight: 600;
}

.label-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.muted {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}
</style>
