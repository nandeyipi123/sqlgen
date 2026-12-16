<script setup lang="ts">
// 前台主布局：顶部导航（智能问答 / 字段速查 / 枚举速查 / 组织速查；历史会话入口由 SHOW_HISTORY_NAV 控制）+ 使用人 + 管理入口 + 退出
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Setting, SwitchButton, UserFilled } from '@element-plus/icons-vue'

import { getHealth } from '@/api/health'
import type { HealthResult } from '@/api/types'
import KnowledgeBaseSelect from '@/components/KnowledgeBaseSelect.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

/** 后端健康状态：检测中 / 正常 / 已连接但未配大模型 / 连不上 */
type HealthState = 'checking' | 'ok' | 'degraded' | 'down'
const healthState = ref<HealthState>('checking')
const health = ref<HealthResult | null>(null)

/**
 * 功能开关：顶部导航「历史会话」入口暂时隐藏（/history 路由保留，改 true 即可恢复）
 */
const SHOW_HISTORY_NAV = false

const activeMenu = computed<string>(() => {
  if (route.path.startsWith('/history')) return '/history'
  if (route.path.startsWith('/dict/enums')) return '/dict/enums'
  if (route.path.startsWith('/dict/orgs')) return '/dict/orgs'
  if (route.path.startsWith('/dict')) return '/dict'
  return '/chat'
})

const healthText = computed<string>(() => {
  switch (healthState.value) {
    case 'checking':
      return '服务检测中'
    case 'ok':
      return '服务正常'
    case 'degraded':
      return '未配置大模型'
    case 'down':
      return '后端未连接'
  }
})

const healthTagType = computed<'success' | 'warning' | 'danger' | 'info'>(() => {
  switch (healthState.value) {
    case 'ok':
      return 'success'
    case 'degraded':
      return 'warning'
    case 'down':
      return 'danger'
    default:
      return 'info'
  }
})

const healthTooltip = computed<string>(() => {
  if (healthState.value === 'checking') return '正在检测后端服务...'
  if (healthState.value === 'down') return '无法连接后端（127.0.0.1:8080），点击重新检测'
  if (health.value !== null) {
    const llm = health.value.llmConfigured ? '大模型已配置' : '大模型未配置（DEEPSEEK_API_KEY 缺失）'
    return `后端 v${health.value.version} · ${llm} · 试跑档位 ${health.value.execVerifyMode}（点击重新检测）`
  }
  return '点击重新检测'
})

async function checkHealth(): Promise<void> {
  healthState.value = 'checking'
  try {
    const result = await getHealth()
    health.value = result
    healthState.value = result.llmConfigured ? 'ok' : 'degraded'
  } catch {
    health.value = null
    healthState.value = 'down'
  }
}

function goAdmin(): void {
  void router.push(auth.isAdmin ? '/admin' : '/admin/login')
}

async function handleLogout(): Promise<void> {
  await auth.logout()
  // 退出前台时一并清掉管理员 token，避免换人后直接进入后台
  auth.adminLogout()
  ElMessage.success('已退出登录')
  await router.replace('/login')
}

onMounted(() => {
  void checkHealth()
})
</script>

<template>
  <div class="front-layout">
    <header class="front-header">
      <div class="header-left">
        <div class="brand" role="button" tabindex="0" @click="router.push('/chat')">
          <span class="brand-mark">SQL</span>
          <span class="brand-text">
            <strong>SQLGen</strong>
            <small>电力营销智能取数</small>
          </span>
        </div>
        <el-menu class="header-menu" mode="horizontal" :default-active="activeMenu" :ellipsis="false" router>
          <el-menu-item index="/chat">智能问答</el-menu-item>
          <el-menu-item v-if="SHOW_HISTORY_NAV" index="/history">历史会话</el-menu-item>
          <el-menu-item index="/dict">字段速查</el-menu-item>
          <el-menu-item index="/dict/enums">枚举速查</el-menu-item>
          <el-menu-item index="/dict/orgs">组织速查</el-menu-item>
        </el-menu>
      </div>

      <div class="header-right">
        <KnowledgeBaseSelect width="230px" />
        <el-tooltip :content="healthTooltip" placement="bottom-end">
          <el-tag class="health-tag" :type="healthTagType" size="small" effect="plain" @click="checkHealth">
            {{ healthText }}
          </el-tag>
        </el-tooltip>
        <el-divider direction="vertical" />
        <div class="operator-pill">
          <el-icon class="operator-icon"><UserFilled /></el-icon>
          <span class="operator-name">{{ auth.operatorName !== '' ? auth.operatorName : '未命名使用人' }}</span>
        </div>
        <el-button link type="primary" :icon="Setting" @click="goAdmin">管理入口</el-button>
        <el-button link :icon="SwitchButton" @click="handleLogout">退出</el-button>
      </div>
    </header>

    <main class="front-main">
      <router-view />
    </main>

    <footer class="front-footer">SQLGen · 内部工具 · 生成结果请核对后使用</footer>
  </div>
</template>

<style scoped>
.front-layout {
  display: flex;
  flex-direction: column;
  height: 100vh;
}

.front-header {
  flex: 0 0 auto;
  height: var(--sqlgen-header-height);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 0 24px;
  background: var(--sqlgen-panel);
  border-bottom: 1px solid var(--sqlgen-border);
  box-shadow: 0 1px 2px rgb(15 23 42 / 3%);
  z-index: 10;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 28px;
  min-width: 0;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  user-select: none;
  flex: 0 0 auto;
}

.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  box-shadow: 0 3px 10px rgb(37 99 235 / 26%);
  color: #fff;
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.brand-text strong {
  font-size: 16px;
  font-weight: 700;
  color: var(--sqlgen-text);
  letter-spacing: -0.01em;
}

.brand-text small {
  font-size: 11.5px;
  color: var(--sqlgen-text-muted);
  margin-top: 1px;
}

.header-menu {
  height: var(--sqlgen-header-height);
  border-bottom: none;
  --el-menu-active-color: var(--sqlgen-accent);
  --el-menu-hover-text-color: var(--sqlgen-accent);
  --el-menu-hover-bg-color: transparent;
}

.header-menu :deep(.el-menu-item) {
  height: var(--sqlgen-header-height);
  line-height: var(--sqlgen-header-height);
  padding: 0 16px;
  font-size: 14px;
  font-weight: 500;
  color: var(--sqlgen-text-secondary);
  border-bottom: 2px solid transparent;
}

.header-menu :deep(.el-menu-item.is-active) {
  color: var(--sqlgen-accent);
  font-weight: 600;
  border-bottom-color: var(--sqlgen-accent);
  background: transparent;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 0 0 auto;
}

.health-tag {
  cursor: pointer;
}

.operator-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--sqlgen-bg-subtle);
  border: 1px solid var(--sqlgen-border-subtle);
}

.operator-icon {
  color: var(--sqlgen-text-muted);
  font-size: 14px;
}

.operator-name {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 500;
  color: var(--sqlgen-text);
}

.front-main {
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  background: var(--sqlgen-bg);
}

.front-footer {
  flex: 0 0 auto;
  padding: 7px 0;
  text-align: center;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  background: var(--sqlgen-panel);
  border-top: 1px solid var(--sqlgen-border-subtle);
}
</style>
