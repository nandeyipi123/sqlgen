<script setup lang="ts">
/**
 * 组织速查（M16 树形浏览）
 * 先看公司，展开下级供电所/服务站，再复制组织编号用于标准提问。
 * 数据优先用 /dict/orgs/tree；接口不可用时用旧分页接口拉全 + 前端按 parentNo 组树。
 */
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, Expand, Fold, Refresh, Search } from '@element-plus/icons-vue'

import { getDictOrgs, getDictOrgsTree } from '@/api/dict'
import type { DictOrgItem, DictOrgNode } from '@/api/types'
import { useKnowledgeStore } from '@/stores/knowledge'
import { copyText } from '@/utils/clipboard'
import { kbEmptyText } from '@/utils/kb-filter'

interface TreeInstance {
  filter: (value: string) => void
  store: { nodesMap: Record<string, { expand: () => void; collapse: () => void }> }
}

const kb = useKnowledgeStore()
const loading = ref(false)
const roots = ref<DictOrgNode[]>([])
const total = ref(0)
const matched = ref(0)
const compatMode = ref(false)
const loadError = ref('')
const keyword = ref('')
const expandedKeys = ref<string[]>([])
const treeKey = ref(0)
const treeRef = ref<TreeInstance | null>(null)
const visibleSet = ref<Set<string>>(new Set())

const totalText = computed<string>(() => {
  const base = `共 ${total.value} 个单位`
  return keyword.value.trim() !== '' ? `${base}（匹配 ${matched.value} 个）` : base
})

/** 层级标签：优先按名称后缀判断，再按 level 兜底 */
function levelLabel(node: DictOrgNode): string {
  if (node.orgName.includes('服务站')) return '服务站'
  if (
    node.orgName.includes('供电所') ||
    node.orgName.includes('供电分公司') ||
    node.orgName.includes('供电公司') ||
    node.orgName.includes('供电中心')
  ) {
    return '供电所'
  }
  if (node.level !== null && node.level <= 2) return '公司'
  return node.level === 3 ? '供电所' : '服务站'
}

function levelTagType(node: DictOrgNode): 'success' | 'warning' | 'info' {
  const label = levelLabel(node)
  if (label === '公司') return 'success'
  if (label === '供电所') return 'warning'
  return 'info'
}

function countNodes(nodes: DictOrgNode[]): number {
  return nodes.reduce((sum, node) => sum + 1 + countNodes(node.children), 0)
}

/** 默认展开 level 0~1（省集团 + 板块公司） */
function collectDefaultKeys(nodes: DictOrgNode[], keys: string[] = []): string[] {
  for (const node of nodes) {
    if (node.level !== null && node.level <= 1) keys.push(node.orgNo)
    collectDefaultKeys(node.children, keys)
  }
  return keys
}

/** 用旧分页接口拉全部组织，再按 parentNo 组树（兼容模式） */
async function loadFallbackTree(): Promise<void> {
  const all: DictOrgItem[] = []
  let page = 1
  const size = 200
  let expectedTotal = Number.POSITIVE_INFINITY
  while (page <= 20) {
    const result = await getDictOrgs(kb.currentKbId, '', page, size)
    if (!result.available) throw new Error('组织接口不可用')
    all.push(...result.list)
    expectedTotal = result.total
    if (all.length >= expectedTotal || result.list.length === 0) break
    page += 1
  }

  const nodeMap = new Map<string, DictOrgNode>()
  for (const item of all) {
    nodeMap.set(item.orgNo, {
      orgNo: item.orgNo,
      orgName: item.orgName,
      shortName: item.shortName,
      level: item.level,
      parentNo: item.parentNo,
      namePath: item.namePath,
      matched: false,
      childrenCount: 0,
      children: [],
    })
  }
  const builtRoots: DictOrgNode[] = []
  for (const node of nodeMap.values()) {
    const parent = node.parentNo !== null && node.parentNo !== '' ? nodeMap.get(node.parentNo) : undefined
    if (parent !== undefined) parent.children.push(node)
    else builtRoots.push(node)
  }
  const sortNodes = (nodes: DictOrgNode[]): void => {
    nodes.sort((a, b) => a.orgNo.localeCompare(b.orgNo))
    for (const node of nodes) {
      node.childrenCount = node.children.length
      sortNodes(node.children)
    }
  }
  sortNodes(builtRoots)
  roots.value = builtRoots
  total.value = all.length
  matched.value = all.length
}

async function loadTree(): Promise<void> {
  loading.value = true
  loadError.value = ''
  keyword.value = ''
  try {
    const result = await getDictOrgsTree(kb.currentKbId)
    if (result.available) {
      compatMode.value = false
      roots.value = result.roots
      total.value = result.total > 0 ? result.total : countNodes(result.roots)
      matched.value = result.matched > 0 ? result.matched : total.value
    } else {
      compatMode.value = true
      await loadFallbackTree()
    }
    expandedKeys.value = collectDefaultKeys(roots.value)
    visibleSet.value = new Set()
    treeKey.value += 1
  } catch (error) {
    roots.value = []
    total.value = 0
    matched.value = 0
    loadError.value = error instanceof Error ? error.message : '加载组织数据失败'
  } finally {
    loading.value = false
  }
}

function expandAll(): void {
  const nodesMap = treeRef.value?.store.nodesMap ?? {}
  for (const node of Object.values(nodesMap)) node.expand()
}

function collapseAll(): void {
  const nodesMap = treeRef.value?.store.nodesMap ?? {}
  for (const node of Object.values(nodesMap)) node.collapse()
}

function nodeMatches(node: DictOrgNode, value: string): boolean {
  const text = value.toLowerCase()
  return (
    node.orgName.toLowerCase().includes(text) ||
    (node.shortName ?? '').toLowerCase().includes(text) ||
    node.orgNo.toLowerCase().includes(text)
  )
}

/** 过滤：命中节点或包含命中后代时保留（父子链条自动保留） */
function buildVisibleSet(nodes: DictOrgNode[], value: string, set: Set<string>): boolean {
  let anyHit = false
  for (const node of nodes) {
    const childHit = buildVisibleSet(node.children, value, set)
    const hit = nodeMatches(node, value) || childHit
    if (hit) {
      set.add(node.orgNo)
      anyHit = true
    }
  }
  return anyHit
}

function filterNode(value: string, data: unknown): boolean {
  if (value.trim() === '') return true
  const node = data as DictOrgNode
  return visibleSet.value.has(node.orgNo)
}

/** 统计真正命中的节点数（不含因父子链被保留的祖先，避免"匹配 N 个"虚高） */
function countMatches(nodes: DictOrgNode[], value: string): number {
  let count = 0
  for (const node of nodes) {
    if (nodeMatches(node, value)) count += 1
    count += countMatches(node.children, value)
  }
  return count
}

async function applyKeywordFilter(): Promise<void> {
  const value = keyword.value.trim()
  if (treeRef.value === null) return
  if (value === '') {
    treeRef.value.filter('')
    expandedKeys.value = collectDefaultKeys(roots.value)
    visibleSet.value = new Set()
    treeKey.value += 1
    return
  }
  const set = new Set<string>()
  buildVisibleSet(roots.value, value, set)
  visibleSet.value = set
  matched.value = countMatches(roots.value, value)
  expandAll()
  await nextTick()
  treeRef.value.filter(value)
}

watch(keyword, () => {
  void applyKeywordFilter()
})

watch(
  () => kb.currentKbId,
  () => {
    void loadTree()
  },
)

onMounted(async () => {
  void kb.load()
  await loadTree()
})

/** 高亮命中片段 */
function highlightSegments(text: string): Array<{ text: string; hit: boolean }> {
  const value = keyword.value.trim()
  if (value === '') return [{ text, hit: false }]
  const lowerText = text.toLowerCase()
  const lowerValue = value.toLowerCase()
  const segments: Array<{ text: string; hit: boolean }> = []
  let index = 0
  while (index < text.length) {
    const hitIndex = lowerText.indexOf(lowerValue, index)
    if (hitIndex < 0) {
      segments.push({ text: text.slice(index), hit: false })
      break
    }
    if (hitIndex > index) segments.push({ text: text.slice(index, hitIndex), hit: false })
    segments.push({ text: text.slice(hitIndex, hitIndex + value.length), hit: true })
    index = hitIndex + value.length
  }
  return segments
}

async function copyOrgNo(orgNo: string): Promise<void> {
  const copied = await copyText(orgNo)
  if (copied) ElMessage.success(`已复制组织编号：${orgNo}`)
  else ElMessage.error('复制失败，请手动选中复制')
}
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">组织速查</h2>
        <p class="page-subtitle">展开公司看下级供电所/服务站，复制组织编号用于标准提问。</p>
        <el-tag class="kb-tag" size="small" type="info" effect="plain">知识库：{{ kb.kbName(kb.currentKbId) }}</el-tag>
      </div>
      <el-button :icon="Refresh" :loading="loading" @click="loadTree">刷新</el-button>
    </div>

    <el-alert
      class="explain-banner"
      type="info"
      show-icon
      :closable="false"
      title="提问时请使用『组织编号』（如 5100120），不要用单位名称；展开公司可看下级供电所。"
      description="组织编号是模型识别统计范围的唯一依据；单位名称可能有重名或简称，容易统计错。"
    />

    <el-alert
      v-if="compatMode"
      class="compat-alert"
      type="warning"
      show-icon
      :closable="false"
      title="树形接口不可用，已使用兼容模式"
      description="已通过旧组织接口拉取全部单位并在前端按上级编号组树，不影响使用。"
    />

    <el-alert
      v-if="loadError !== ''"
      class="compat-alert"
      type="error"
      show-icon
      :closable="false"
      :title="loadError"
      description="请稍后刷新重试；若持续失败请联系管理员。"
    />

    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="search-input"
          clearable
          :prefix-icon="Search"
          placeholder="搜索单位名称 / 简称 / 组织编号，例如：达州、北坝、510010233"
        />
        <el-button :icon="Expand" @click="expandAll">展开全部</el-button>
        <el-button :icon="Fold" @click="collapseAll">收起全部</el-button>
        <span class="count-hint">{{ totalText }}</span>
      </div>
    </el-card>

    <el-card shadow="never" class="tree-card">
      <div v-if="!loading && roots.length === 0" class="empty-hint">
        <p>{{ kbEmptyText(kb.kbName(kb.currentKbId), '组织字典') }}</p>
        <p v-if="kb.currentKbId === 1" class="empty-sub">示例库不支持组织编号，请切换到营销库查询。</p>
      </div>
      <el-tree
        v-else
        ref="treeRef"
        :key="treeKey"
        v-loading="loading"
        :data="roots"
        node-key="orgNo"
        :props="{ children: 'children', label: 'orgName' }"
        :default-expanded-keys="expandedKeys"
        :filter-node-method="filterNode"
        :expand-on-click-node="false"
        class="org-tree"
        empty-text="暂无组织数据"
      >
        <template #default="{ data }">
          <span class="org-node">
            <span class="org-name">
              <template v-for="(segment, index) in highlightSegments(data.orgName)" :key="index">
                <span :class="{ 'is-hit': segment.hit }">{{ segment.text }}</span>
              </template>
            </span>
            <span v-if="data.shortName !== null && data.shortName !== '' && data.shortName !== data.orgName" class="org-short">
              （{{ data.shortName }}）
            </span>
            <span class="org-code mono">{{ data.orgNo }}</span>
            <el-tag size="small" effect="plain" :type="levelTagType(data)">{{ levelLabel(data) }}</el-tag>
            <span v-if="data.childrenCount > 0" class="children-count">下级 {{ data.childrenCount }} 个</span>
            <el-button link type="primary" size="small" :icon="CopyDocument" @click.stop="copyOrgNo(data.orgNo)">
              复制编号
            </el-button>
          </span>
        </template>
      </el-tree>
    </el-card>
  </div>
</template>

<style scoped>
.kb-tag {
  margin-top: 8px;
}

.explain-banner {
  margin-bottom: 14px;
}

.compat-alert {
  margin-bottom: 14px;
}

.toolbar-card {
  margin-bottom: 14px;
}

.toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.search-input {
  width: 440px;
}

.count-hint {
  margin-left: auto;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.tree-card {
  min-height: 260px;
}

.empty-hint {
  padding: 48px 16px;
  text-align: center;
  color: var(--sqlgen-text-muted);
}

.empty-sub {
  margin-top: 6px;
  font-size: 12px;
}

.org-tree {
  --el-tree-node-content-height: 34px;
}

.org-node {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding-right: 8px;
}

.org-name {
  font-size: 13px;
  color: var(--sqlgen-text-primary);
}

.org-name .is-hit {
  color: var(--el-color-danger);
  font-weight: 600;
  background: var(--el-color-danger-light-9);
  border-radius: 3px;
  padding: 0 2px;
}

.org-short {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.org-code {
  font-size: 12px;
  color: var(--sqlgen-text-secondary);
  background: #f5f7fa;
  border-radius: 4px;
  padding: 1px 6px;
}

.children-count {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.mono {
  font-family: var(--sqlgen-font-mono);
}
</style>
