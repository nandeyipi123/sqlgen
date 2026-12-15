<script setup lang="ts">
/**
 * 数据预览表格（docs/04 §6.5：columns 字符串数组 + rows 二维数组，前端自行组合）
 * - 动态列、列宽按内容估算（110~320px）
 * - 单元格超过 40 字截断 + tooltip 显示全文
 * - 空态文案「查询成功但返回 0 行」
 * - 最多展示前 10 行（与后端返回的预览行数一致）
 */
import { computed } from 'vue'

import type { TableCell } from '@/api/types'
import { formatRowCount } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    /** 列名 */
    columns: string[]
    /** 二维数组：每行元素顺序与 columns 对应（后端最多给 10 行预览） */
    rows: TableCell[][]
    /** 后端返回的总行数 min(实际, 2000) */
    rowCount?: number | null
    /** 行数是否被截断（契约 §3.3 rowCountCapped） */
    rowCountCapped?: boolean
    /** 空数据文案 */
    emptyText?: string
  }>(),
  {
    rowCount: null,
    rowCountCapped: false,
    emptyText: '查询成功但返回 0 行',
  },
)

const MAX_PREVIEW_ROWS = 10
const MAX_CELL_LENGTH = 40
const MIN_COLUMN_WIDTH = 110
const MAX_COLUMN_WIDTH = 320

interface PreviewRow {
  rowKey: number
  cells: TableCell[]
}

const previewRows = computed<PreviewRow[]>(() =>
  props.rows.slice(0, MAX_PREVIEW_ROWS).map((cells, index) => ({ rowKey: index, cells })),
)

/** 只截取展示用的行，列宽按表头 + 前 10 行内容粗估 */
const columnWidths = computed<number[]>(() =>
  props.columns.map((column, index) => {
    const sampleLengths = props.rows
      .slice(0, MAX_PREVIEW_ROWS)
      .map((row) => cellText(row[index]).length)
    const longest = Math.max(column.length, ...sampleLengths, 0)
    const estimated = Math.min(longest, MAX_CELL_LENGTH) * 14 + 56
    return Math.min(Math.max(estimated, MIN_COLUMN_WIDTH), MAX_COLUMN_WIDTH)
  }),
)

/** 单元格显示文本：null / undefined 显示 — */
function cellText(value: TableCell | undefined): string {
  if (value === null || value === undefined) return '—'
  return String(value)
}

function isTruncated(value: TableCell | undefined): boolean {
  return cellText(value).length > MAX_CELL_LENGTH
}

function truncateText(value: TableCell | undefined): string {
  return `${cellText(value).slice(0, MAX_CELL_LENGTH)}…`
}

const previewHint = computed<string>(() => {
  const total = props.rowCount
  if (total === null || total === undefined) return ''
  if (total <= previewRows.value.length && !props.rowCountCapped) return ''
  const totalText = props.rowCountCapped ? '2000+ 行（已截断）' : `${formatRowCount(total)} 行`
  return `仅展示前 ${previewRows.value.length} 行，共 ${totalText}`
})
</script>

<template>
  <div class="data-table">
    <el-table
      :data="previewRows"
      row-key="rowKey"
      size="small"
      border
      stripe
      max-height="320"
      :empty-text="emptyText"
      class="data-table-body"
    >
      <el-table-column
        v-for="(column, index) in columns"
        :key="`${column}-${index}`"
        :label="column"
        :min-width="columnWidths[index]"
        show-overflow-tooltip
      >
        <template #default="{ row }">
          <el-tooltip
            v-if="isTruncated(row.cells[index])"
            :content="cellText(row.cells[index])"
            placement="top"
            :show-after="300"
          >
            <span class="cell-text">{{ truncateText(row.cells[index]) }}</span>
          </el-tooltip>
          <span v-else class="cell-text">{{ cellText(row.cells[index]) }}</span>
        </template>
      </el-table-column>
    </el-table>

    <p v-if="previewHint !== ''" class="data-table-hint">{{ previewHint }}</p>
  </div>
</template>

<style scoped>
.data-table {
  width: 100%;
}

.data-table-body {
  width: 100%;
}

.cell-text {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.data-table-hint {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}
</style>
