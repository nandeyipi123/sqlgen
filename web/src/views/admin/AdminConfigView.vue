<script setup lang="ts">
/**
 * 系统配置页（docs/04 §5.6）
 * 核心：试跑档位三档开关（AUTO / MANUAL / OFF）—— 甲方明确要求「可随时暂停试跑省钱」。
 * 另含日 token 预算、LLM 模型 / API Key 状态、今日用量。
 */
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Select } from '@element-plus/icons-vue'

import { getAdminConfig, getAdminStats, updateAdminConfig } from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { AdminConfig, AdminStats, ExecVerifyMode } from '@/api/types'

/** 三档档位说明（文案面向甲方，强调成本 / 可信度差异） */
interface ModeOption {
  value: ExecVerifyMode
  title: string
  tagline: string
  tagType: 'success' | 'warning' | 'info'
  highlight: string
  points: string[]
}

const MODE_OPTIONS: ModeOption[] = [
  {
    value: 'AUTO',
    title: 'AUTO · 自动试跑',
    tagline: '最准，默认推荐',
    tagType: 'success',
    highlight: '每次生成后自动用只读账号试跑',
    points: [
      '结果标记「已验证」，并展示前 10 行数据预览',
      'SQL 基本可保证能跑通，复制到 Navicat 直接使用',
      '每问多约 0.1 秒试跑时间，几乎无感',
    ],
  },
  {
    value: 'MANUAL',
    title: 'MANUAL · 手动验证',
    tagline: '平衡，按需验证',
    tagType: 'warning',
    highlight: '只生成不自动试跑，需要时点【验证一下】',
    points: [
      '生成结果先标记「待验证」，不占用业务库时间',
      '使用人确认需要数据时，再手动触发一次试跑',
      '适合已比较信任 SQL 质量、想省试跑开销的场景',
    ],
  },
  {
    value: 'SCHEMA',
    title: 'SCHEMA · 仅结构校验',
    tagline: '最快，无数据',
    tagType: 'info',
    highlight: '只 EXPLAIN 校验表和字段，不执行 SQL',
    points: [
      '结果标记「结构已校验」，不返回数据预览与行数',
      '适合没有数据/只关心表结构的知识库（如营销库 epmp）',
      '仅校验表字段是否存在，不验证数据正确性',
    ],
  },
  {
    value: 'OFF',
    title: 'OFF · 只生成不试跑',
    tagline: '最省钱，最快',
    tagType: 'info',
    highlight: '完全不碰业务库，成本最低',
    points: [
      '结果标记「未验证」，无数据预览',
      '生成速度最快，且不会对业务库产生任何查询',
      '复制 SQL 到 Navicat 执行前，请自行核对正确性',
    ],
  },
]

const pending = ref(false)
const loading = ref(false)
const saving = ref(false)
const config = ref<AdminConfig | null>(null)
const stats = ref<AdminStats | null>(null)

const form = ref({
  execVerifyMode: 'AUTO' as ExecVerifyMode,
  dailyTokenBudget: 2_000_000,
  llmModel: 'deepseek-chat',
})

const selectedMode = computed<ModeOption>(
  () => MODE_OPTIONS.find((item) => item.value === form.value.execVerifyMode) ?? MODE_OPTIONS[0],
)

const dirty = computed<boolean>(() => {
  const current = config.value
  if (current === null) return false
  return (
    current.execVerifyMode !== form.value.execVerifyMode ||
    current.dailyTokenBudget !== form.value.dailyTokenBudget ||
    current.llmModel !== form.value.llmModel
  )
})

const budgetUsedPct = computed<number>(() => {
  const snapshot = stats.value
  if (snapshot === null) return 0
  // 保留 1 位小数，与页面文案保持一致
  return Number(Math.min(100, Math.max(0, snapshot.budgetUsedPct)).toFixed(1))
})

const todayTokensText = computed<string>(() =>
  stats.value === null ? '—' : stats.value.todayTokens.toLocaleString('zh-CN'),
)

const todayCostText = computed<string>(() =>
  stats.value === null ? '—' : `¥ ${stats.value.todayCost.toFixed(4)}`,
)

function handleError(error: unknown, action: string): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, `${action}失败，请稍后重试`))
}

function normalizeConfig(data: AdminConfig): void {
  config.value = data
  form.value = {
    execVerifyMode: data.execVerifyMode,
    dailyTokenBudget: data.dailyTokenBudget,
    llmModel: data.llmModel,
  }
}

async function loadConfig(): Promise<void> {
  loading.value = true
  try {
    const [configData, statsData] = await Promise.all([getAdminConfig(), getAdminStats()])
    normalizeConfig(configData)
    stats.value = statsData
    pending.value = false
  } catch (error) {
    handleError(error, '加载配置')
  } finally {
    loading.value = false
  }
}

function selectMode(mode: ExecVerifyMode): void {
  form.value.execVerifyMode = mode
}

async function handleSave(): Promise<void> {
  if (form.value.dailyTokenBudget < 100_000) {
    ElMessage.warning('日预算建议不低于 100,000 tokens')
    return
  }
  if (form.value.llmModel.trim() === '') {
    ElMessage.warning('模型名不能为空')
    return
  }
  const previousMode = config.value?.execVerifyMode
  saving.value = true
  try {
    const updated = await updateAdminConfig({
      execVerifyMode: form.value.execVerifyMode,
      dailyTokenBudget: form.value.dailyTokenBudget,
      llmModel: form.value.llmModel.trim(),
    })
    normalizeConfig(updated)
    // 回读一次，确认后端确实保存成功
    const readback = await getAdminConfig()
    normalizeConfig(readback)
    if (form.value.execVerifyMode === 'OFF' && previousMode !== 'OFF') {
      ElMessageBox.alert(
        '已关闭自动试跑：之后生成的 SQL 会标记「未验证」且没有数据预览。\n如发现结果不稳定，请及时切回 AUTO。',
        '已切到 OFF 档位（省钱模式）',
        { type: 'warning', confirmButtonText: '知道了' },
      )
    } else if (form.value.execVerifyMode === 'MANUAL' && previousMode !== 'MANUAL') {
      ElMessage.success('已切到 MANUAL 档位：生成后需手动点【验证一下】')
    } else {
      ElMessage.success('配置已保存并生效')
    }
    stats.value = await getAdminStats()
  } catch (error) {
    handleError(error, '保存配置')
  } finally {
    saving.value = false
  }
}

function handleReset(): void {
  if (config.value !== null) normalizeConfig(config.value)
  ElMessage.info('已恢复为当前生效配置')
}

onMounted(() => {
  void loadConfig()
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">系统配置</h2>
        <p class="page-subtitle">试跑档位决定「结果可信度 / 成本」的平衡，改完保存立即生效。</p>
      </div>
      <div class="header-actions">
        <el-button :icon="Refresh" :loading="loading" @click="loadConfig">重新加载</el-button>
        <el-button :disabled="!dirty" @click="handleReset">恢复</el-button>
        <el-button type="primary" :icon="Select" :loading="saving" :disabled="!dirty" @click="handleSave">
          保存配置
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口开发中"
      description="系统配置接口尚未上线，页面已按 docs/04 §5.6 契约实现，接口就绪后刷新即可。"
    />

    <el-skeleton v-if="loading && config === null" :rows="8" animated />

    <template v-else>
      <!-- 试跑档位 -->
      <el-card shadow="never" class="config-card">
        <template #header>
          <div class="card-title">
            <span class="card-title-text">试跑档位</span>
            <el-tag :type="selectedMode.tagType" effect="dark" size="small">{{ selectedMode.title }}</el-tag>
            <span class="card-title-hint">甲方可随时在此暂停试跑，降低业务库压力与调用成本</span>
          </div>
        </template>

        <div class="mode-grid">
          <button
            v-for="mode in MODE_OPTIONS"
            :key="mode.value"
            type="button"
            class="mode-card"
            :class="{ 'is-selected': form.execVerifyMode === mode.value }"
            @click="selectMode(mode.value)"
          >
            <div class="mode-head">
              <span class="mode-radio" :class="{ 'is-checked': form.execVerifyMode === mode.value }" />
              <div class="mode-head-text">
                <span class="mode-title">{{ mode.title }}</span>
                <el-tag :type="mode.tagType" size="small" effect="plain">{{ mode.tagline }}</el-tag>
              </div>
            </div>
            <p class="mode-highlight">{{ mode.highlight }}</p>
            <ul class="mode-points">
              <li v-for="(point, index) in mode.points" :key="index">{{ point }}</li>
            </ul>
          </button>
        </div>

        <el-alert
          v-if="form.execVerifyMode === 'OFF'"
          class="mode-warn"
          type="warning"
          show-icon
          :closable="false"
          title="当前选择 OFF：生成后将不执行任何 SQL，结果标记「未验证」"
          description="这是成本最低的模式，但 SQL 未经执行确认，复制到 Navicat 前请务必人工核对。"
        />
        <el-alert
          v-else-if="form.execVerifyMode === 'SCHEMA'"
          class="mode-warn"
          type="info"
          show-icon
          :closable="false"
          title="当前选择 SCHEMA：只做结构校验（EXPLAIN），不执行 SQL、无数据预览"
          description="适合没有数据/只关心表结构的知识库（如营销库 epmp）。结果标记「结构已校验」，仅校验表字段是否存在，不验证数据正确性。"
        />
        <el-alert
          v-else-if="form.execVerifyMode === 'MANUAL'"
          class="mode-warn"
          type="info"
          show-icon
          :closable="false"
          title="当前选择 MANUAL：生成后需要手动点【验证一下】"
          description="适合想控制试跑时机的场景；使用人看不到数据预览，除非主动验证。"
        />
      </el-card>

      <!-- 预算与模型 -->
      <div class="config-columns">
        <el-card shadow="never" class="config-card">
          <template #header>
            <div class="card-title">
              <span class="card-title-text">日 token 预算</span>
              <span class="card-title-hint">超出后当日拒绝生成，避免费用失控</span>
            </div>
          </template>

          <el-form label-width="110px">
            <el-form-item label="每日预算">
              <el-input-number
                v-model="form.dailyTokenBudget"
                :min="100_000"
                :max="100_000_000"
                :step="100_000"
                controls-position="right"
                class="budget-input"
              />
              <span class="unit">tokens / 天</span>
            </el-form-item>
          </el-form>

          <div class="usage-block">
            <div class="usage-head">
              <span>今日已用</span>
              <span class="usage-value">
                {{ todayTokensText }} <span class="muted">/ {{ form.dailyTokenBudget.toLocaleString('zh-CN') }}</span>
              </span>
            </div>
            <el-progress
              :percentage="budgetUsedPct"
              :stroke-width="10"
              :status="budgetUsedPct >= 90 ? 'exception' : budgetUsedPct >= 70 ? 'warning' : ''"
            />
            <div class="usage-meta">
              <span>占比 {{ budgetUsedPct.toFixed(1) }}%</span>
              <span>今日调用 {{ stats !== null ? stats.todayCalls : '—' }} 次</span>
              <span>估算费用 {{ todayCostText }}</span>
            </div>
          </div>
        </el-card>

        <el-card shadow="never" class="config-card">
          <template #header>
            <div class="card-title">
              <span class="card-title-text">大模型配置</span>
              <el-tag :type="config?.llmConfigured ? 'success' : 'danger'" size="small" effect="plain">
                {{ config?.llmConfigured ? 'API Key 已配置' : 'API Key 未配置' }}
              </el-tag>
            </div>
          </template>

          <el-form label-width="110px">
            <el-form-item label="模型">
              <el-input v-model="form.llmModel" placeholder="deepseek-chat" />
            </el-form-item>
            <el-form-item label="接口地址">
              <el-input :model-value="config?.llmBaseUrl ?? ''" readonly class="mono" />
            </el-form-item>
            <el-form-item label="API Key">
              <el-tag :type="config?.llmConfigured ? 'success' : 'danger'" size="small" effect="plain">
                {{ config?.llmConfigured ? '已配置（只读）' : '未配置' }}
              </el-tag>
            </el-form-item>
          </el-form>
          <el-alert
            type="info"
            :closable="false"
            show-icon
            title="API Key 只读"
            description="出于安全考虑，Key 只能通过后端环境变量 DEEPSEEK_API_KEY 配置，页面上不可查看或修改。"
          />
        </el-card>
      </div>

      <div class="config-footer">
        <span v-if="dirty" class="dirty-hint">有未保存的修改</span>
        <span v-else class="saved-hint">配置已与后端一致</span>
      </div>
    </template>
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pending-alert {
  margin-bottom: 16px;
}

.config-card {
  margin-bottom: 16px;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.card-title-text {
  font-size: 15px;
  font-weight: 600;
}

.card-title-hint {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.mode-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.mode-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 18px;
  text-align: left;
  background: #fbfcfe;
  border: 1.5px solid var(--sqlgen-border);
  border-radius: var(--sqlgen-radius-md);
  cursor: pointer;
  transition: border-color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
}

.mode-card:hover {
  border-color: var(--sqlgen-accent-border);
  transform: translateY(-1px);
  box-shadow: var(--sqlgen-shadow-xs);
}

.mode-card.is-selected {
  border-color: var(--sqlgen-accent);
  background: var(--sqlgen-accent-soft);
  box-shadow: 0 4px 14px rgb(37 99 235 / 12%);
}

.mode-head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.mode-radio {
  flex: 0 0 auto;
  width: 16px;
  height: 16px;
  margin-top: 2px;
  border: 2px solid #c0c8d4;
  border-radius: 50%;
  background: #fff;
}

.mode-radio.is-checked {
  border-color: var(--sqlgen-accent);
  box-shadow: inset 0 0 0 3px var(--sqlgen-accent);
}

.mode-head-text {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.mode-title {
  font-size: 14px;
  font-weight: 600;
}

.mode-highlight {
  margin: 0;
  font-size: 13px;
  color: var(--sqlgen-text);
}

.mode-points {
  margin: 0;
  padding-left: 18px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--sqlgen-text-secondary);
}

.mode-warn {
  margin-top: 14px;
}

.config-columns {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.budget-input {
  width: 190px;
}

.unit {
  margin-left: 8px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.usage-block {
  margin-top: 4px;
  padding: 12px 14px;
  background: #f8fafc;
  border-radius: 8px;
}

.usage-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 13px;
}

.usage-value {
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.usage-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.muted {
  color: var(--sqlgen-text-muted);
  font-weight: 400;
}

.config-footer {
  display: flex;
  justify-content: flex-end;
  font-size: 12px;
}

.dirty-hint {
  color: var(--el-color-warning);
}

.saved-hint {
  color: var(--sqlgen-text-muted);
}

@media (max-width: 1100px) {
  .mode-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .config-columns {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
