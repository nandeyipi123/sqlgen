<script setup lang="ts">
/**
 * SQL 卡片：CodeMirror 6 只读 + SQL 高亮 + 复制 + 下载 + 格式化/原文切换
 *
 * 展示、复制、下载都使用 `displaySql`（WYSIWYG）：
 * - 默认展示后端格式化 SQL（sqlPretty）；
 * - sqlPretty 缺失/为空时退回 sql 原文；
 * - 切到【查看原文】后，展示/复制/下载均为 props.sql 原文。
 * 任何情况下都不会拼接后端执行时包在外层的 SELECT * FROM (...) LIMIT。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, Download } from '@element-plus/icons-vue'

import { EditorState } from '@codemirror/state'
import { EditorView, lineNumbers } from '@codemirror/view'
import { sql } from '@codemirror/lang-sql'
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language'
import { tags } from '@lezer/highlight'

import { buildSqlFileName } from '@/utils/format'

const props = defineProps<{
  /** message.sql 原文（格式化缺失/切到原文视图时使用） */
  sql: string
  /** 后端格式化后的 SQL（展示优先；可能缺失） */
  sqlPretty?: string
  /** 用户问题，用于下载文件名前缀 */
  question?: string
}>()

const editorHost = ref<HTMLDivElement | null>(null)
let editorView: EditorView | null = null

/** 是否有后端格式化版本 */
const hasPretty = computed<boolean>(() => (props.sqlPretty ?? '').trim() !== '' && (props.sqlPretty ?? '').trim() !== props.sql.trim())

/** 默认展示格式化版本；没有格式化版本时自动展示原文 */
const showPretty = ref(true)

/** 当前展示内容（展示 / 复制 / 下载均使用它） */
const displaySql = computed<string>(() => (showPretty.value && hasPretty.value ? (props.sqlPretty ?? '') : props.sql))

/** 当前是否处于格式化视图（用于复制 toast 区分「格式化」/「原文」） */
const isFormattedView = computed<boolean>(() => showPretty.value && hasPretty.value)

const displayLineCount = computed<number>(() => displaySql.value.split('\n').length)
const displayCharCount = computed<number>(() => displaySql.value.length)

/** 长 SQL 才显示展开/收起：格式化后超过 25 行，或原文超过 800 字符 */
const isLongSql = computed<boolean>(() => displayLineCount.value > 25 || props.sql.length > 800)
const expanded = ref(false)

/** 明显更强的 SQL 语法高亮（关键字/字符串/数字/注释/类型/操作符） */
const sqlHighlightStyle = HighlightStyle.define([
  { tag: tags.keyword, color: '#2563eb', fontWeight: '600' },
  { tag: tags.string, color: '#0a7c42' },
  { tag: tags.number, color: '#b45309' },
  { tag: tags.comment, color: '#8a94a6', fontStyle: 'italic' },
  { tag: [tags.operator, tags.punctuation], color: '#6b7280' },
  { tag: [tags.typeName, tags.bool], color: '#7c3aed' },
])

/** 只读编辑器主题：与整体内部工具风格一致，信息密度高 */
const editorTheme = EditorView.theme({
  '&': {
    backgroundColor: '#f8fafc',
    fontSize: '13px',
  },
  '&.cm-focused': {
    outline: 'none',
  },
  '.cm-content': {
    padding: '10px 12px',
    fontFamily: "'Cascadia Mono', Consolas, 'Courier New', monospace",
    lineHeight: '1.6',
  },
  '.cm-gutters': {
    backgroundColor: '#f8fafc',
    color: '#a0a8b5',
    border: 'none',
  },
  '.cm-gutterElement': {
    padding: '0 8px 0 12px',
  },
  '.cm-scroller': {
    maxHeight: '360px',
    overflow: 'auto',
  },
  '.cm-activeLine': {
    backgroundColor: 'transparent',
  },
  '.cm-activeLineGutter': {
    backgroundColor: 'transparent',
  },
})

function createEditor(): void {
  if (editorHost.value === null) return
  editorView = new EditorView({
    state: EditorState.create({
      doc: displaySql.value,
      extensions: [
        lineNumbers(),
        sql(),
        syntaxHighlighting(sqlHighlightStyle),
        EditorState.readOnly.of(true),
        EditorView.editable.of(false),
        EditorView.lineWrapping,
        editorTheme,
      ],
    }),
    parent: editorHost.value,
  })
}

onMounted(createEditor)

// 展示内容变化（原文/格式化/切换）时同步编辑器
watch(displaySql, (nextSql) => {
  if (editorView === null) return
  editorView.dispatch({
    changes: { from: 0, to: editorView.state.doc.length, insert: nextSql },
  })
})

onBeforeUnmount(() => {
  editorView?.destroy()
  editorView = null
})

function toggleView(): void {
  if (!hasPretty.value) return
  showPretty.value = !showPretty.value
}

/** 复制到剪贴板：优先 Clipboard API，失败降级 execCommand（内网 http 场景常见）；始终复制原文 */
/** 复制到剪贴板：复制当前显示内容（格式化视图=多行；原文视图=原文）；失败降级 execCommand */
async function copySql(): Promise<void> {
  const content = displaySql.value
  if (content.trim() === '') {
    ElMessage.warning('当前没有可复制的 SQL')
    return
  }
  const versionLabel = isFormattedView.value ? '（格式化）' : '（原文）'
  try {
    if (navigator.clipboard !== undefined && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(content)
        ElMessage.success(`SQL 已复制${versionLabel}`)
        return
      } catch {
        // 继续走兜底方案
      }
    }
    if (fallbackCopy(content)) {
      ElMessage.success(`SQL 已复制${versionLabel}`)
    } else {
      ElMessage.error('复制失败，请手动选中 SQL 复制')
    }
  } catch {
    ElMessage.error('复制失败，请手动选中 SQL 复制')
  }
}

function fallbackCopy(text: string): boolean {
  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', '')
  textarea.style.position = 'fixed'
  textarea.style.top = '-9999px'
  textarea.style.left = '-9999px'
  document.body.appendChild(textarea)
  textarea.select()
  const copied = document.execCommand('copy')
  document.body.removeChild(textarea)
  return copied
}

/** 下载 .sql：问题前 20 字 + yyyyMMddHHmm.sql；下载当前显示内容 */
function downloadSql(): void {
  const content = displaySql.value
  if (content.trim() === '') {
    ElMessage.warning('当前没有可下载的 SQL')
    return
  }
  const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
  const objectUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = buildSqlFileName(props.question)
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(objectUrl)
  ElMessage.success('SQL 文件已下载')
}
</script>

<template>
  <div class="sql-block" :class="{ 'is-expanded': expanded }">
    <div class="sql-toolbar">
      <div class="sql-toolbar-left">
        <span class="sql-label">SQL</span>
        <span class="sql-stats">{{ displayLineCount }} 行 · {{ displayCharCount }} 字符</span>
        <el-tag v-if="hasPretty && showPretty" size="small" type="success" effect="plain">已格式化</el-tag>
        <el-tag v-else-if="hasPretty" size="small" type="info" effect="plain">原文</el-tag>
      </div>
      <div class="sql-actions">
        <el-button v-if="hasPretty" link size="small" @click="toggleView">
          {{ showPretty ? '查看原文' : '查看格式化' }}
        </el-button>
        <el-button v-if="isLongSql" link size="small" @click="expanded = !expanded">
          {{ expanded ? '收起' : '展开' }}
        </el-button>
        <el-button
          link
          size="small"
          :icon="CopyDocument"
          title="复制当前显示的 SQL（默认格式化，可切原文）"
          @click="copySql"
        >
          复制
        </el-button>
        <el-button link size="small" :icon="Download" @click="downloadSql">下载 .sql</el-button>
      </div>
    </div>
    <div ref="editorHost" class="sql-editor" />
  </div>
</template>

<style scoped>
.sql-block {
  border-bottom: 1px solid var(--sqlgen-border);
}

.sql-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 18px;
  background: var(--sqlgen-bg-subtle);
  border-bottom: 1px solid var(--sqlgen-border-subtle);
}

.sql-toolbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.sql-label {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.5px;
  color: var(--sqlgen-text-secondary);
}

.sql-stats {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  white-space: nowrap;
}

.sql-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.sql-editor {
  width: 100%;
}

.sql-editor :deep(.cm-editor) {
  width: 100%;
}

.sql-block.is-expanded .sql-editor :deep(.cm-scroller) {
  max-height: none;
}
</style>
