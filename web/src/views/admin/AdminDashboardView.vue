<script setup lang="ts">
/** 管理概览：用量、知识库进度、试跑档位与快捷入口 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ChatDotRound,
  Connection,
  Files,
  Refresh,
  Setting,
} from '@element-plus/icons-vue'

import { getAdminConfig, getAdminStats } from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { AdminConfig, AdminStats, ExecVerifyMode } from '@/api/types'
import { useKnowledgeStore } from '@/stores/knowledge'
import { formatElapsed } from '@/utils/format'

const router = useRouter()
const loading = ref(false)
const pending = ref(false)
const kb = useKnowledgeStore()
const stats = ref<AdminStats | null>(null)
const config = ref<AdminConfig | null>(null)

const MODE_META: Record<ExecVerifyMode, { label: string; type: 'success' | 'warning' | 'info'; desc: string }> = {
  AUTO: { label: 'AUTO 自动试跑', type: 'success', desc: '结果最可信，每次多约 0.1 秒' },
  MANUAL: { label: 'MANUAL 手动验证', type: 'warning', desc: '需要时点【验证一下】，更省成本' },
  SCHEMA: { label: 'SCHEMA 结构校验', type: 'info', desc: '只 EXPLAIN 校验表字段，不执行、无数据' },
  OFF: { label: 'OFF 只生成不试跑', type: 'info', desc: '不碰业务库，结果标记未验证' },
}

const modeMeta = computed(() => (config.value === null ? null : MODE_META[config.value.execVerifyMode]))

const budgetPct = computed<number>(() => {
  if (stats.value === null) return 0
  return Number(Math.min(100, Math.max(0, stats.value.budgetUsedPct)).toFixed(1))
})

const reviewProgressPct = computed<number>(() => {
  if (stats.value === null || stats.value.totalColumns === 0) return 0
  return Math.round((stats.value.reviewedColumns / stats.value.totalColumns) * 100)
})

const pendingColumns = computed<number>(() => stats.value?.pendingColumns ?? 0)

async function loadData(): Promise<void> {
  loading.value = true
  try {
    const [statsData, configData] = await Promise.all([getAdminStats(kb.currentKbId), getAdminConfig()])
    stats.value = statsData
    config.value = configData
    pending.value = false
  } catch (error) {
    if (isApiNotFound(error)) {
      pending.value = true
    } else {
      ElMessage.error(toErrorMessage(error, '加载概览失败'))
    }
  } finally {
    loading.value = false
  }
}

watch(
  () => kb.currentKbId,
  () => {
    void loadData()
  },
)

onMounted(async () => {
  void kb.load()
  await loadData()
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">管理概览</h2>
        <p class="page-subtitle">今日用量、知识库审核进度与试跑档位一屏掌握。</p>
        <div class="kb-line">
          <el-tag size="small" type="info" effect="plain">知识库：{{ kb.kbName(kb.currentKbId) }}</el-tag>
          <span class="kb-note">统计按当前知识库；后端暂未支持分库统计时显示全局汇总</span>
        </div>
      </div>
      <el-button :icon="Refresh" :loading="loading" @click="loadData">刷新</el-button>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口开发中"
      description="管理概览接口尚未上线，页面已按 docs/04 §5.6 契约实现，接口就绪后刷新即可。"
    />

    <el-skeleton v-if="loading && stats === null" :rows="8" animated />

    <template v-else>
      <!-- 今日用量 -->
      <div class="stat-grid">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">今日问答</div>
          <div class="stat-value">{{ stats?.todayCalls ?? '—' }}<span class="stat-unit">次</span></div>
          <div class="stat-hint">平均耗时 {{ stats !== null ? formatElapsed(stats.avgElapsedMs) : '—' }}</div>
        </el-card>
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">今日 tokens</div>
          <div class="stat-value">{{ stats !== null ? stats.todayTokens.toLocaleString('zh-CN') : '—' }}</div>
          <el-progress :percentage="budgetPct" :stroke-width="6" :show-text="false" class="stat-progress" />
          <div class="stat-hint">预算占比 {{ budgetPct.toFixed(1) }}%</div>
        </el-card>
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">今日估算费用</div>
          <div class="stat-value">¥ {{ stats !== null ? stats.todayCost.toFixed(2) : '—' }}</div>
          <div class="stat-hint">预算 {{ stats !== null ? stats.budget.toLocaleString('zh-CN') : '—' }} tokens / 天</div>
        </el-card>
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">生成成功率</div>
          <div class="stat-value">{{ stats !== null ? stats.successRate.toFixed(1) : '—' }}<span class="stat-unit">%</span></div>
          <div class="stat-hint">按今日已结束的问答统计</div>
        </el-card>
      </div>

      <div class="overview-row">
        <!-- 知识库进度 -->
        <el-card shadow="never" class="overview-card">
          <template #header>
            <div class="card-title">
              <span class="card-title-text">知识库审核进度</span>
              <el-tag type="warning" size="small" effect="plain">待审 {{ pendingColumns }} 个字段</el-tag>
            </div>
          </template>
          <div class="review-progress">
            <div class="review-progress-head">
              <span>已审核字段</span>
              <span>
                <strong>{{ stats?.reviewedColumns ?? '—' }}</strong>
                <span class="muted"> / {{ stats?.totalColumns ?? '—' }}</span>
              </span>
            </div>
            <el-progress :percentage="reviewProgressPct" :stroke-width="10" />
            <p class="review-tip">
              中文名与枚举值审核后会注入提示词，直接决定生成 SQL 的准确率。
            </p>
            <el-button type="primary" plain class="quick-action" @click="router.push('/admin/dict')">
              去审核字段字典
            </el-button>
          </div>
        </el-card>

        <!-- 试跑档位 -->
        <el-card shadow="never" class="overview-card">
          <template #header>
            <div class="card-title">
              <span class="card-title-text">当前试跑档位</span>
              <el-tag v-if="modeMeta !== null" :type="modeMeta.type" size="small" effect="dark">
                {{ modeMeta.label }}
              </el-tag>
            </div>
          </template>
          <div v-if="modeMeta !== null" class="mode-info">
            <p class="mode-desc">{{ modeMeta.desc }}</p>
            <el-descriptions :column="1" size="small" border>
              <el-descriptions-item label="档位">{{ config?.execVerifyMode }}</el-descriptions-item>
              <el-descriptions-item label="日预算">{{ config?.dailyTokenBudget.toLocaleString('zh-CN') }} tokens</el-descriptions-item>
              <el-descriptions-item label="模型">{{ config?.llmModel }}</el-descriptions-item>
              <el-descriptions-item label="API Key">
                <el-tag :type="config?.llmConfigured ? 'success' : 'danger'" size="small" effect="plain">
                  {{ config?.llmConfigured ? '已配置' : '未配置' }}
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>
            <el-button type="primary" plain class="quick-action" @click="router.push('/admin/config')">
              调整试跑开关 / 预算
            </el-button>
          </div>
          <el-empty v-else description="配置加载中" :image-size="60" />
        </el-card>
      </div>

      <!-- 快捷入口 -->
      <div class="entry-grid">
        <el-card shadow="hover" class="entry-card" @click="router.push('/admin/dict')">
          <el-icon class="entry-icon"><Files /></el-icon>
          <div>
            <div class="entry-title">字段字典审核</div>
            <div class="entry-desc">AI 生成中文名草案 → 人工批量审核</div>
          </div>
        </el-card>
        <el-card shadow="hover" class="entry-card" @click="router.push('/admin/datasource')">
          <el-icon class="entry-icon"><Connection /></el-icon>
          <div>
            <div class="entry-title">数据源</div>
            <div class="entry-desc">只读连接校验 · 同步表结构</div>
          </div>
        </el-card>
        <el-card shadow="hover" class="entry-card" @click="router.push('/admin/config')">
          <el-icon class="entry-icon"><Setting /></el-icon>
          <div>
            <div class="entry-title">系统配置</div>
            <div class="entry-desc">试跑三档开关 · 日预算 · 模型</div>
          </div>
        </el-card>
        <el-card shadow="hover" class="entry-card" @click="router.push('/admin/chat-log')">
          <el-icon class="entry-icon"><ChatDotRound /></el-icon>
          <div>
            <div class="entry-title">问答日志</div>
            <div class="entry-desc">查看生成记录与失败原因</div>
          </div>
        </el-card>
      </div>

      <!-- 知识沉淀计数 -->
      <div class="stat-grid small">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">口径字典</div>
          <div class="stat-value small">{{ stats?.glossaryCount ?? '—' }}<span class="stat-unit">条</span></div>
        </el-card>
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">范例库</div>
          <div class="stat-value small">{{ stats?.exampleCount ?? '—' }}<span class="stat-unit">条</span></div>
        </el-card>
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">待审字段</div>
          <div class="stat-value small">{{ pendingColumns }}<span class="stat-unit">个</span></div>
        </el-card>
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">已审核字段</div>
          <div class="stat-value small">{{ stats?.reviewedColumns ?? '—' }}<span class="stat-unit">/ {{ stats?.totalColumns ?? '—' }}</span></div>
        </el-card>
      </div>
    </template>
  </div>
</template>

<style scoped>
.kb-line {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
}

.kb-note {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.pending-alert {
  margin-bottom: 16px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 18px;
}

.stat-grid.small {
  margin-top: 18px;
}

.stat-card {
  position: relative;
  overflow: hidden;
}

.stat-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: linear-gradient(90deg, #2563eb 0%, #60a5fa 100%);
  opacity: 0.75;
}

.stat-grid.small .stat-card::before {
  background: linear-gradient(90deg, #94a3b8 0%, #cbd5e1 100%);
  opacity: 0.6;
}

.stat-label {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--sqlgen-text-muted);
}

.stat-value {
  margin-top: 8px;
  font-size: 28px;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.02em;
  color: var(--sqlgen-text);
  font-variant-numeric: tabular-nums;
}

.stat-value.small {
  font-size: 22px;
}

.stat-unit {
  margin-left: 4px;
  font-size: 12.5px;
  font-weight: 400;
  color: var(--sqlgen-text-muted);
}

.stat-hint {
  margin-top: 8px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.stat-progress {
  margin-top: 10px;
}

.overview-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.card-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.card-title-text {
  font-size: 15px;
  font-weight: 600;
  color: var(--sqlgen-text);
}

.review-progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  font-size: 13px;
}

.muted {
  color: var(--sqlgen-text-muted);
}

.review-tip {
  margin: 12px 0 14px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--sqlgen-text-muted);
}

.quick-action {
  width: 100%;
}

.mode-info .mode-desc {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--sqlgen-text-secondary);
}

.mode-info .quick-action {
  margin-top: 14px;
}

.entry-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-top: 18px;
}

.entry-card {
  cursor: pointer;
}

.entry-card:hover {
  transform: translateY(-2px);
}

.entry-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
}

.entry-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  padding: 10px;
  border-radius: 10px;
  font-size: 22px;
  color: var(--sqlgen-accent);
  background: var(--sqlgen-accent-soft);
  flex: 0 0 auto;
}

.entry-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--sqlgen-text);
}

.entry-desc {
  margin-top: 3px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

@media (max-width: 1200px) {
  .stat-grid,
  .entry-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .overview-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
