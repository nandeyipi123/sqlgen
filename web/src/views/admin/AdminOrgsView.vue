<script setup lang="ts">
/**
 * 组织字典（M5）
 * 把「永安电力」这类单位名映射成 org_no；数字不准确会导致按单位统计错。
 */
import { onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'

import { getOrgList, updateOrg } from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { OrgItem, OrgUpdatePayload } from '@/api/types'
import { useKnowledgeStore } from '@/stores/knowledge'
import { kbEmptyText } from '@/utils/kb-filter'

const kb = useKnowledgeStore()
const pending = ref(false)
const loading = ref(false)
const list = ref<OrgItem[]>([])
const total = ref(0)
const keyword = ref('')
const page = ref(1)
const pageSize = ref(50)

const editDialog = reactive({
  visible: false,
  saving: false,
  id: 0,
  original: null as OrgItem | null,
  orgName: '',
  shortName: '',
  enabled: true,
})

function handleError(error: unknown, action: string): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, `${action}失败，请稍后重试`))
}

async function loadList(): Promise<void> {
  loading.value = true
  try {
    const result = await getOrgList({
      dsId: kb.currentKbId,
      keyword: keyword.value.trim(),
      page: page.value,
      size: pageSize.value,
    })
    list.value = result.list
    total.value = result.total
    pending.value = false
  } catch (error) {
    handleError(error, '加载组织字典')
  } finally {
    loading.value = false
  }
}

function handleSearch(): void {
  page.value = 1
  void loadList()
}

function resetSearch(): void {
  keyword.value = ''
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

function openEdit(row: OrgItem): void {
  editDialog.id = row.id
  editDialog.original = row
  editDialog.orgName = row.orgName
  editDialog.shortName = row.shortName ?? ''
  editDialog.enabled = row.enabled
  editDialog.visible = true
}

/** 只提交用户改动过的字段 */
async function submitEdit(): Promise<void> {
  const original = editDialog.original
  if (original === null) return
  const orgName = editDialog.orgName.trim()
  if (orgName === '') {
    ElMessage.warning('单位名称不能为空')
    return
  }
  const payload: OrgUpdatePayload = {}
  if (orgName !== original.orgName) payload.orgName = orgName
  if (editDialog.shortName.trim() !== (original.shortName ?? '')) payload.shortName = editDialog.shortName.trim()
  if (editDialog.enabled !== original.enabled) payload.enabled = editDialog.enabled
  if (Object.keys(payload).length === 0) {
    editDialog.visible = false
    ElMessage.info('没有修改内容')
    return
  }
  editDialog.saving = true
  try {
    await updateOrg(editDialog.id, payload)
    editDialog.visible = false
    ElMessage.success('组织信息已保存')
    await loadList()
  } catch (error) {
    handleError(error, '保存组织信息')
  } finally {
    editDialog.saving = false
  }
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
        <h2 class="page-title">组织字典</h2>
        <p class="page-subtitle">用于把「永安电力」这类单位名映射成 org_no。数字不准确会导致按单位统计错。</p>
      </div>
      <div class="header-actions">
        <el-tag size="small" type="info" effect="plain">知识库：{{ kb.kbName(kb.currentKbId) }}</el-tag>
        <el-button :icon="Refresh" :loading="loading" @click="loadList">刷新</el-button>
      </div>
    </div>

    <el-alert
      class="explain-banner"
      type="info"
      show-icon
      :closable="false"
      title="这个页面是干什么的？"
      description="组织字典用于把「永安电力」这类单位名映射成 org_no。模型按单位统计时依赖这里的名称；数字不准确会导致按单位统计错。"
    />

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口暂不可用"
      description="组织字典接口开发中，页面已按契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <el-input
          v-model="keyword"
          class="filter-input"
          clearable
          :prefix-icon="Search"
          placeholder="搜索单位名称 / org_no / 简称"
          @keydown.enter="handleSearch"
          @clear="resetSearch"
        />
        <el-button type="primary" @click="handleSearch">搜索</el-button>
        <el-button @click="resetSearch">重置</el-button>
        <span class="count-hint">共 {{ total }} 个组织单位</span>
      </div>
    </el-card>

    <el-card shadow="never">
      <el-table
        v-loading="loading"
        :data="list"
        size="small"
        border
        row-key="id"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '组织单位')"
      >
        <el-table-column prop="orgName" label="单位名称" min-width="200">
          <template #default="{ row }">
            <span class="org-name">{{ row.orgName }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="orgNo" label="org_no" width="140">
          <template #default="{ row }">
            <span class="mono">{{ row.orgNo }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="level" label="层级" width="70" align="center">
          <template #default="{ row }">
            <span>{{ row.level !== null ? row.level : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="parentNo" label="上级" width="140">
          <template #default="{ row }">
            <span class="mono muted">{{ row.parentNo !== null && row.parentNo !== '' ? row.parentNo : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="id_path" min-width="240">
          <template #default="{ row }">
            <el-tooltip :content="row.idPath ?? ''" placement="top">
              <span class="mono path-text">{{ row.idPath ?? '—' }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="简称" width="130">
          <template #default="{ row }">
            <span>{{ row.shortName !== null && row.shortName !== '' ? row.shortName : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="启用" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.enabled ? 'success' : 'info'" size="small" effect="plain">
              {{ row.enabled ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEdit(row as OrgItem)">编辑</el-button>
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

    <el-dialog v-model="editDialog.visible" title="编辑组织单位" width="520px" :close-on-click-modal="false">
      <el-form label-width="90px">
        <el-form-item label="org_no">
          <span class="mono">{{ editDialog.original !== null ? editDialog.original.orgNo : '' }}</span>
        </el-form-item>
        <el-form-item label="单位名称" required>
          <el-input v-model="editDialog.orgName" maxlength="100" show-word-limit placeholder="例如：永安电力" />
        </el-form-item>
        <el-form-item label="简称">
          <el-input v-model="editDialog.shortName" maxlength="50" placeholder="可选" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="editDialog.enabled" />
        </el-form-item>
      </el-form>
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="保存后立即影响按单位统计"
        description="改名会影响模型按单位统计时使用的名称，请与业务口径保持一致。"
      />
      <template #footer>
        <el-button @click="editDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="editDialog.saving" @click="submitEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.explain-banner {
  margin-bottom: 14px;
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

.filter-input {
  width: 360px;
}

.count-hint {
  margin-left: auto;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.org-name {
  font-weight: 600;
}

.muted {
  color: var(--sqlgen-text-muted);
}

.path-text {
  display: inline-block;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: var(--sqlgen-text-secondary);
}

.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
</style>
