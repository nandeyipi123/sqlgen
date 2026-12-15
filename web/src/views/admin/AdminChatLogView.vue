<script setup lang="ts">
/**
 * 问答日志（M6）
 * 按当前知识库查看问答记录；后端 M12 前不支持 dsId 时按 SQL 表名前缀兜底过滤。
 */
import { onMounted, ref, watch } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

import { getChatLogs } from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { ChatLogItem } from '@/api/types'
import StatusBadge from '@/components/StatusBadge.vue'
import { useKnowledgeStore } from '@/stores/knowledge'
import { kbEmptyText, sqlBelongsToKb } from '@/utils/kb-filter'

const kb = useKnowledgeStore()
const pending = ref(false)
const loading = ref(false)
const items = ref<ChatLogItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

async function loadList(): Promise<void> {
  loading.value = true
  try {
    const result = await getChatLogs({ dsId: kb.currentKbId, page: page.value, size: pageSize.value })
    if (result.dsScoped) {
      items.value = result.list
      total.value = result.total
    } else {
      items.value = result.list.filter((item) => sqlBelongsToKb(item.sql ?? '', kb.currentKbId))
      total.value = items.value.length
    }
    pending.value = false
  } catch (error) {
    if (isApiNotFound(error)) {
      pending.value = true
      return
    }
    items.value = []
    total.value = 0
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

onMounted(async () => {
  void kb.load()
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

    <el-card shadow="never">
      <el-table
        v-loading="loading"
        :data="items"
        size="small"
        border
        row-key="id"
        :empty-text="kbEmptyText(kb.kbName(kb.currentKbId), '问答记录')"
      >
        <el-table-column type="expand" width="36">
          <template #default="{ row }">
            <div class="log-detail">
              <div class="detail-label">SQL</div>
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
  </div>
</template>

<style scoped>
.kb-tag {
  margin-top: 8px;
}

.pending-alert {
  margin-bottom: 14px;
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
</style>
