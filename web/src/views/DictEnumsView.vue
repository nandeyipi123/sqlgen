<script setup lang="ts">
/**
 * 枚举速查（M15）
 * 前台把枚举值/代码字典展示给用户：按字段查、按值反查、代码类型汇总，方便核对与改写 SQL。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, Refresh, Search } from '@element-plus/icons-vue'

import { getDictEnumField, getDictEnumSearch, getDictEnumTypes, searchDictColumns } from '@/api/dict'
import type {
  DictColumnSearchItem,
  DictEnumFieldResult,
  DictEnumSearchItem,
  DictEnumTypeItem,
} from '@/api/types'
import { useKnowledgeStore } from '@/stores/knowledge'
import { copyText } from '@/utils/clipboard'
import { kbEmptyText, tableBelongsToKb } from '@/utils/kb-filter'

const kb = useKnowledgeStore()

const activeTab = ref<'field' | 'value'>('field')
const fieldKeyword = ref('')
const candidates = ref<DictColumnSearchItem[]>([])
const candidatesLoading = ref(false)
const selectedField = ref<DictColumnSearchItem | null>(null)
const fieldResult = ref<DictEnumFieldResult | null>(null)
const fieldLoading = ref(false)
const fieldUnavailable = ref(false)

const valueKeyword = ref('')
const searchResults = ref<DictEnumSearchItem[]>([])
const searchLoading = ref(false)
const searchUnavailable = ref(false)

const types = ref<DictEnumTypeItem[]>([])
const typesLoading = ref(false)
const typesUnavailable = ref(false)
const typesExpanded = ref<string[]>([])

const fieldTitle = computed<string>(() => {
  if (selectedField.value === null) return ''
  return `${selectedField.value.tableName}.${selectedField.value.columnName}`
})

const fieldDisplayName = computed<string>(() => {
  if (selectedField.value === null) return ''
  return selectedField.value.columnDisplayName ?? selectedField.value.columnName
})

const hintText = computed<string>(() => fieldResult.value?.hint ?? '')

async function loadCandidates(): Promise<void> {
  const text = fieldKeyword.value.trim()
  if (text === '') {
    candidates.value = []
    return
  }
  candidatesLoading.value = true
  try {
    const result = await searchDictColumns(text, 20, kb.currentKbId)
    candidates.value = result.dsScoped
      ? result.list
      : result.list.filter((item) => tableBelongsToKb(item.tableName, kb.currentKbId))
  } catch (error) {
    candidates.value = []
    ElMessage.error(error instanceof Error ? error.message : '搜索字段失败，请稍后重试')
  } finally {
    candidatesLoading.value = false
  }
}

async function openField(item: DictColumnSearchItem): Promise<void> {
  selectedField.value = item
  fieldKeyword.value = `${item.tableName}.${item.columnName}`
  candidates.value = []
  fieldLoading.value = true
  fieldUnavailable.value = false
  try {
    const result = await getDictEnumField(kb.currentKbId, item.tableName, item.columnName)
    fieldUnavailable.value = !result.available
    fieldResult.value = result.data
  } catch (error) {
    fieldResult.value = null
    ElMessage.error(error instanceof Error ? error.message : '加载枚举值失败')
  } finally {
    fieldLoading.value = false
  }
}

async function openFieldByName(tableName: string, columnName: string, displayName = ''): Promise<void> {
  activeTab.value = 'field'
  await openField({
    tableName,
    columnName,
    columnDisplayName: displayName,
    tableDisplayName: '',
    dataType: '',
  })
}

async function runValueSearch(): Promise<void> {
  const text = valueKeyword.value.trim()
  if (text === '') {
    searchResults.value = []
    return
  }
  searchLoading.value = true
  try {
    const result = await getDictEnumSearch(text, kb.currentKbId, 50)
    searchUnavailable.value = !result.available
    searchResults.value = result.list
  } catch (error) {
    searchResults.value = []
    ElMessage.error(error instanceof Error ? error.message : '反查枚举失败，请稍后重试')
  } finally {
    searchLoading.value = false
  }
}

async function loadTypes(): Promise<void> {
  typesLoading.value = true
  try {
    const result = await getDictEnumTypes(kb.currentKbId)
    typesUnavailable.value = !result.available
    types.value = result.list
  } catch (error) {
    types.value = []
    console.warn('[dict/enums/types] 加载失败', error)
  } finally {
    typesLoading.value = false
  }
}

async function useCodeType(codeType: string): Promise<void> {
  activeTab.value = 'value'
  valueKeyword.value = codeType
  await runValueSearch()
}

async function copy(value: string): Promise<void> {
  const copied = await copyText(value)
  if (copied) ElMessage.success('已复制')
  else ElMessage.error('复制失败，请手动选中复制')
}

function resetField(): void {
  fieldKeyword.value = ''
  candidates.value = []
  selectedField.value = null
  fieldResult.value = null
  fieldUnavailable.value = false
}

watch(
  () => kb.currentKbId,
  () => {
    resetField()
    valueKeyword.value = ''
    searchResults.value = []
    searchUnavailable.value = false
    void loadTypes()
  },
)

onMounted(async () => {
  void kb.load()
  await loadTypes()
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">枚举速查</h2>
        <p class="page-subtitle">查字段的枚举值/代码含义，核对或改写 SQL 时用；值可一键复制。</p>
        <el-tag class="kb-tag" size="small" type="info" effect="plain">知识库：{{ kb.kbName(kb.currentKbId) }}</el-tag>
      </div>
      <div class="header-actions">
        <el-button :icon="Refresh" :loading="typesLoading" @click="loadTypes">刷新</el-button>
      </div>
    </div>

    <el-card shadow="never" class="types-card">
      <el-collapse v-model="typesExpanded">
        <el-collapse-item name="types">
          <template #title>
            <span class="types-title">代码类型汇总</span>
            <span class="types-sub">{{ types.length > 0 ? `${types.length} 类` : '接口开发中' }}</span>
          </template>
          <el-alert
            v-if="typesUnavailable"
            type="info"
            show-icon
            :closable="false"
            title="代码类型汇总接口开发中"
            description="后端接口上线后这里会展示每类代码的值数量与使用字段数量。"
          />
          <el-table v-else v-loading="typesLoading" :data="types" size="small" border max-height="260">
            <el-table-column label="代码类型" min-width="180">
              <template #default="{ row }">
                <el-button link type="primary" class="mono" @click="useCodeType(row.codeType)">{{ row.codeType }}</el-button>
              </template>
            </el-table-column>
            <el-table-column prop="valueCount" label="值数量" width="100" align="right" />
            <el-table-column prop="fieldCount" label="字段数量" width="110" align="right" />
          </el-table>
        </el-collapse-item>
      </el-collapse>
    </el-card>

    <el-tabs v-model="activeTab" class="lookup-tabs">
      <!-- 按字段查 -->
      <el-tab-pane label="按字段查" name="field">
        <el-card shadow="never" class="search-card">
          <div class="search-bar">
            <el-input
              v-model="fieldKeyword"
              class="search-input"
              clearable
              :prefix-icon="Search"
              placeholder="搜索表名 / 字段名 / 字段中文名，例如：电压、volt_code"
              @keydown.enter="loadCandidates"
              @clear="resetField"
            />
            <el-button type="primary" :loading="candidatesLoading" @click="loadCandidates">搜索字段</el-button>
            <el-button @click="resetField">重置</el-button>
          </div>

          <div v-if="candidates.length > 0" class="candidate-list">
            <button
              v-for="item in candidates"
              :key="`${item.tableName}.${item.columnName}`"
              type="button"
              class="candidate-item"
              @click="openField(item)"
            >
              <span class="candidate-code mono">{{ item.tableName }}.{{ item.columnName }}</span>
              <span class="candidate-name">{{ item.columnDisplayName ?? '未标注中文名' }}</span>
            </button>
          </div>
          <div v-else-if="!candidatesLoading && fieldKeyword.trim() !== '' && selectedField === null" class="empty-hint">
            {{ kbEmptyText(kb.kbName(kb.currentKbId), '字段') }}
          </div>
        </el-card>

        <el-card v-if="selectedField !== null" shadow="never" class="result-card">
          <div class="field-head">
            <div>
              <span class="field-code mono">{{ fieldTitle }}</span>
              <span class="field-name">{{ fieldDisplayName }}</span>
            </div>
            <div class="field-tags">
              <el-tag v-if="fieldResult?.codeType" size="small" type="success" effect="plain">
                codeType：{{ fieldResult.codeType }}
              </el-tag>
              <el-tag v-if="fieldResult?.resolvedBy" size="small" type="info" effect="plain">
                解析方式：{{ fieldResult.resolvedBy }}
              </el-tag>
            </div>
          </div>

          <el-alert
            v-if="fieldUnavailable"
            type="info"
            show-icon
            :closable="false"
            title="枚举字段接口开发中"
            description="后端接口上线后，这里会显示该字段对应的枚举值。"
          />
          <el-alert
            v-else-if="hintText !== ''"
            type="info"
            show-icon
            :closable="false"
            :title="hintText"
          />

          <el-table
            v-if="fieldResult !== null && fieldResult.list.length > 0"
            v-loading="fieldLoading"
            :data="fieldResult.list"
            size="small"
            border
            row-key="value"
            class="value-table"
          >
            <el-table-column label="值" width="160">
              <template #default="{ row }">
                <span class="mono">{{ row.value }}</span>
                <el-button link type="primary" size="small" :icon="CopyDocument" @click="copy(row.value)" />
              </template>
            </el-table-column>
            <el-table-column label="中文含义" min-width="260">
              <template #default="{ row }">
                <span>{{ row.name !== '' ? row.name : '未标注' }}</span>
                <el-button link type="primary" size="small" :icon="CopyDocument" @click="copy(row.name)" />
              </template>
            </el-table-column>
          </el-table>
          <el-empty
            v-else-if="!fieldLoading && !fieldUnavailable && fieldResult !== null && hintText === ''"
            :description="kbEmptyText(kb.kbName(kb.currentKbId), '枚举值')"
            :image-size="56"
          />
        </el-card>
      </el-tab-pane>

      <!-- 按值/代码反查 -->
      <el-tab-pane label="按值/代码反查" name="value">
        <el-card shadow="never" class="search-card">
          <div class="search-bar">
            <el-input
              v-model="valueKeyword"
              class="search-input"
              clearable
              :prefix-icon="Search"
              placeholder="输入枚举值或中文名，例如：905、政策性交叉补贴"
              @keydown.enter="runValueSearch"
              @clear="searchResults = []"
            />
            <el-button type="primary" :loading="searchLoading" @click="runValueSearch">反查</el-button>
          </div>
        </el-card>

        <el-alert
          v-if="searchUnavailable"
          class="pending-alert"
          type="info"
          show-icon
          :closable="false"
          title="枚举反查接口开发中"
          description="后端接口上线后，这里会按值/中文名反查代码类型与使用字段。"
        />

        <el-card shadow="never">
          <el-table
            v-loading="searchLoading"
            :data="searchResults"
            size="small"
            border
            :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '枚举值')"
          >
            <el-table-column label="代码类型" width="170">
              <template #default="{ row }">
                <el-button link type="primary" class="mono" @click="useCodeType(row.codeType)">
                  {{ row.codeType }}
                </el-button>
              </template>
            </el-table-column>
            <el-table-column label="值" width="140">
              <template #default="{ row }">
                <span class="mono">{{ row.value }}</span>
                <el-button link type="primary" size="small" :icon="CopyDocument" @click="copy(row.value)" />
              </template>
            </el-table-column>
            <el-table-column prop="name" label="中文名" min-width="200" />
            <el-table-column label="使用该类型的字段" min-width="300">
              <template #default="{ row }">
                <div class="usage-fields">
                  <el-button
                    v-for="field in row.fields"
                    :key="`${field.tableName}.${field.columnName}`"
                    link
                    type="primary"
                    size="small"
                    @click="openFieldByName(field.tableName, field.columnName, field.displayName)"
                  >
                    {{ field.tableName }}.{{ field.columnName }}
                  </el-button>
                  <span v-if="row.fields.length === 0" class="muted">—</span>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
    </el-tabs>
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

.types-card {
  margin-bottom: 14px;
}

.types-title {
  font-size: 13px;
  font-weight: 600;
}

.types-sub {
  margin-left: 10px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.lookup-tabs {
  margin-top: 4px;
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
  width: 460px;
}

.candidate-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.candidate-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 8px 12px;
  text-align: left;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: 8px;
  cursor: pointer;
}

.candidate-item:hover {
  border-color: var(--sqlgen-accent);
}

.candidate-code {
  font-size: 13px;
  font-weight: 600;
}

.candidate-name {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.empty-hint {
  padding: 20px 0;
  font-size: 13px;
  color: var(--sqlgen-text-muted);
  text-align: center;
}

.result-card {
  margin-bottom: 14px;
}

.field-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.field-code {
  font-size: 15px;
  font-weight: 600;
}

.field-name {
  margin-left: 10px;
  font-size: 13px;
  color: var(--sqlgen-text-secondary);
}

.field-tags {
  display: flex;
  align-items: center;
  gap: 8px;
}

.value-table {
  margin-top: 12px;
}

.usage-fields {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
}

.muted {
  color: var(--sqlgen-text-muted);
}

.pending-alert {
  margin-bottom: 14px;
}
</style>
