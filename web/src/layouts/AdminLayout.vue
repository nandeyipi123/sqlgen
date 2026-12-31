<script setup lang="ts">
/**
 * 管理端布局：左侧菜单 + 顶部管理员剩余时间
 * 菜单按 M3 约定：数据源 / 字段字典 / 枚举 / 口径 / 范例库 / 系统配置 / 统计
 * 枚举、口径、范例库、统计本轮为占位，M4 实现。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Back,
  ChatDotRound,
  CollectionTag,
  Connection,
  DataBoard,
  DocumentChecked,
  Files,
  Grid,
  Notebook,
  OfficeBuilding,
  Setting,
  SwitchButton,
} from '@element-plus/icons-vue'

import KnowledgeBaseSelect from '@/components/KnowledgeBaseSelect.vue'
import { useAuthStore } from '@/stores/auth'
import { useKnowledgeStore } from '@/stores/knowledge'
import { useReviewStore } from '@/stores/review'
import { formatRemainingTime, parseBackendDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const kb = useKnowledgeStore()
const reviewStore = useReviewStore()

const activeMenu = computed<string>(() => route.path)
const pageTitle = computed<string>(() => (typeof route.meta.title === 'string' ? route.meta.title : '管理后台'))

/** 管理员 token 倒计时 */
const now = ref<number>(Date.now())
let timer: ReturnType<typeof setInterval> | undefined

const remainingMs = computed<number | null>(() => {
  const timestamp = parseBackendDateTime(auth.adminExpireAt)
  if (timestamp === null) return null
  return timestamp - now.value
})

const remainingText = computed<string>(() => {
  if (remainingMs.value === null) return '有效期未知'
  return `剩余 ${formatRemainingTime(remainingMs.value)}`
})

const remainingTagType = computed<'success' | 'warning' | 'danger'>(() => {
  if (remainingMs.value === null) return 'warning'
  if (remainingMs.value <= 5 * 60_000) return 'danger'
  if (remainingMs.value <= 15 * 60_000) return 'warning'
  return 'success'
})

function handleExpired(): void {
  auth.adminLogout()
  ElMessage.warning('管理员验证已过期，请重新输入管理员密码')
  void router.replace({ path: '/admin/login', query: { redirect: route.fullPath } })
}

function backToFront(): void {
  void router.push(auth.isLoggedIn ? '/chat' : '/login')
}

function handleAdminLogout(): void {
  auth.adminLogout()
  ElMessage.success('已退出管理端')
  void router.replace(auth.isLoggedIn ? '/chat' : '/login')
}

onMounted(() => {
  timer = setInterval(() => {
    now.value = Date.now()
    if (remainingMs.value !== null && remainingMs.value <= 0) {
      handleExpired()
    }
  }, 1000)
  void kb.load().then(() => {
    void reviewStore.refreshPendingCount(kb.currentKbId)
  })
})

watch(
  () => kb.currentKbId,
  (kbId) => {
    void reviewStore.refreshPendingCount(kbId)
  },
)

onBeforeUnmount(() => {
  if (timer !== undefined) clearInterval(timer)
})
</script>

<template>
  <div class="admin-layout">
    <aside class="admin-sidebar">
      <div class="sidebar-brand">
        <span class="brand-mark">SQL</span>
        <div class="brand-text">
          <strong>SQLGen 管理后台</strong>
          <small>业务系统 · 知识库配置</small>
        </div>
      </div>

      <el-menu class="sidebar-menu" :default-active="activeMenu" router>
        <el-menu-item index="/admin">
          <el-icon><DataBoard /></el-icon>
          <span>管理概览</span>
        </el-menu-item>

        <el-menu-item-group title="知识库">
          <el-menu-item index="/admin/datasource">
            <el-icon><Connection /></el-icon>
            <span>数据源</span>
          </el-menu-item>
          <el-menu-item index="/admin/dict">
            <el-icon><Files /></el-icon>
            <span>字段字典审核</span>
          </el-menu-item>
          <el-menu-item index="/admin/table-pool">
            <el-icon><Grid /></el-icon>
            <span>表池管理</span>
          </el-menu-item>
          <el-menu-item index="/admin/enums">
            <el-icon><CollectionTag /></el-icon>
            <span>枚举值</span>
          </el-menu-item>
          <el-menu-item index="/admin/glossary">
            <el-icon><Notebook /></el-icon>
            <span>口径字典</span>
          </el-menu-item>
          <el-menu-item index="/admin/examples">
            <el-icon><CollectionTag /></el-icon>
            <span>范例库</span>
          </el-menu-item>
          <el-menu-item index="/admin/orgs">
            <el-icon><OfficeBuilding /></el-icon>
            <span>组织字典</span>
          </el-menu-item>
        </el-menu-item-group>

        <el-menu-item-group title="系统">
          <el-menu-item index="/admin/config">
            <el-icon><Setting /></el-icon>
            <span>系统配置</span>
          </el-menu-item>
          <el-menu-item index="/admin/reviews">
            <el-icon><DocumentChecked /></el-icon>
            <span>问题审查</span>
            <span v-if="reviewStore.pendingCount > 0" class="menu-badge">
              {{ reviewStore.pendingCount > 99 ? '99+' : reviewStore.pendingCount }}
            </span>
          </el-menu-item>
          <el-menu-item index="/admin/chat-log">
            <el-icon><ChatDotRound /></el-icon>
            <span>问答日志</span>
          </el-menu-item>
        </el-menu-item-group>
      </el-menu>

      <div class="sidebar-footer">
        <el-button link :icon="Back" @click="backToFront">返回前台</el-button>
      </div>
    </aside>

    <div class="admin-main">
      <header class="admin-header">
        <div class="header-title">
          <h1>{{ pageTitle }}</h1>
          <span class="header-sub">所有知识库改动会立即影响问答生成效果</span>
        </div>
        <div class="header-right">
          <KnowledgeBaseSelect width="240px" />
          <span class="kb-scope-hint" title="业务系统选择只影响管理端数据；对话绑定的系统在会话创建时锁定">只影响管理数据，不影响对话</span>
          <el-divider direction="vertical" />
          <el-tooltip :content="`管理员验证剩余时间：${remainingText}`" placement="bottom-end">
            <el-tag :type="remainingTagType" size="small" effect="plain">{{ remainingText }}</el-tag>
          </el-tooltip>
          <el-divider direction="vertical" />
          <el-button link :icon="Back" @click="backToFront">返回前台</el-button>
          <el-button link type="danger" :icon="SwitchButton" @click="handleAdminLogout">退出管理端</el-button>
        </div>
      </header>

      <main class="admin-content">
        <router-view />
      </main>
    </div>
  </div>
</template>

<style scoped>
.admin-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--sqlgen-bg);
}

.admin-sidebar {
  flex: 0 0 232px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: linear-gradient(180deg, #0f172a 0%, #162033 100%);
  color: #cbd5e1;
  border-right: 1px solid rgb(255 255 255 / 6%);
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 11px;
  height: var(--sqlgen-header-height);
  padding: 0 18px;
  border-bottom: 1px solid rgb(255 255 255 / 8%);
}

.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%);
  box-shadow: 0 4px 12px rgb(37 99 235 / 35%);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.4px;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}

.brand-text strong {
  color: #f8fafc;
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.brand-text small {
  color: #94a3b8;
  font-size: 11.5px;
  margin-top: 1px;
}

.sidebar-menu {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 10px 0;
  border-right: none;
  background: transparent;
  --el-menu-bg-color: transparent;
  --el-menu-text-color: #cbd5e1;
  --el-menu-hover-bg-color: rgb(255 255 255 / 6%);
  --el-menu-active-color: #ffffff;
  --el-menu-item-height: 40px;
}

.sidebar-menu :deep(.el-menu-item-group__title) {
  padding: 16px 20px 6px;
  color: #64748b;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.sidebar-menu :deep(.el-menu-item) {
  position: relative;
  margin: 2px 10px;
  padding-left: 14px !important;
  border-radius: 8px;
  font-size: 13.5px;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.sidebar-menu :deep(.el-menu-item .el-icon) {
  font-size: 16px;
  margin-right: 10px;
  color: #94a3b8;
  transition: color 0.16s ease;
}

.sidebar-menu :deep(.el-menu-item:hover .el-icon) {
  color: #e2e8f0;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgb(37 99 235 / 32%) 0%, rgb(37 99 235 / 14%) 100%);
  color: #ffffff;
  font-weight: 500;
}

.sidebar-menu :deep(.el-menu-item.is-active::before) {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  bottom: 8px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: #60a5fa;
}

.sidebar-menu :deep(.el-menu-item.is-active .el-icon) {
  color: #60a5fa;
}

.menu-badge {
  margin-left: auto;
  min-width: 19px;
  height: 19px;
  padding: 0 6px;
  font-size: 11px;
  font-weight: 600;
  line-height: 19px;
  text-align: center;
  color: #fff;
  background: #ef4444;
  border-radius: 999px;
  box-shadow: 0 2px 6px rgb(239 68 68 / 35%);
}

.sidebar-footer {
  flex: 0 0 auto;
  padding: 12px 16px;
  border-top: 1px solid rgb(255 255 255 / 8%);
}

.sidebar-footer :deep(.el-button.is-link) {
  color: #94a3b8;
  font-size: 13px;
}

.sidebar-footer :deep(.el-button.is-link:hover) {
  color: #f8fafc;
}

.admin-main {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.admin-header {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: var(--sqlgen-header-height);
  padding: 0 24px;
  background: var(--sqlgen-panel);
  border-bottom: 1px solid var(--sqlgen-border);
  box-shadow: 0 1px 2px rgb(15 23 42 / 3%);
  z-index: 10;
}

.header-title {
  display: flex;
  align-items: baseline;
  gap: 12px;
  min-width: 0;
}

.header-title h1 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--sqlgen-text);
}

.header-sub {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-scope-hint {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  white-space: nowrap;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 0 0 auto;
}

.admin-content {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  background: var(--sqlgen-bg);
}
</style>
