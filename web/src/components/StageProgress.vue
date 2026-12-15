<script setup lang="ts">
/**
 * 动态阶段进度（docs/04 §3.1 / §3.3）
 *
 * 后端事件数不固定：
 *   AUTO            → RECALL → GENERATING → VALIDATING → VERIFYING（4 个）
 *   OFF / MANUAL    → 不试跑，没有 VERIFYING（3 个）
 * 所以这里按「已收到的阶段事件」动态累加渲染，绝不写死固定 4 个阶段。
 * 状态：前面的阶段已完成（✓）、最后一个进行中（转圈）或失败（✗）。
 */
import { computed } from 'vue'
import { CircleCheckFilled, CircleCloseFilled, Loading, MoreFilled } from '@element-plus/icons-vue'

import type { ChatStage } from '@/api/types'
import { formatElapsed } from '@/utils/format'

const props = defineProps<{
  /** 已收到的阶段事件（按到达顺序动态累加） */
  stages: ChatStage[]
  /** 已耗时（毫秒），父组件定时刷新 */
  elapsedMs: number
  /** 是否失败（event:error / 网络错误） */
  failed: boolean
}>()

/** 已知阶段的展示文案；未知阶段直接显示原始枚举，便于发现契约变化 */
const STAGE_LABELS: Partial<Record<ChatStage, string>> = {
  RECALL: '匹配表结构',
  GENERATING: '生成 SQL',
  VALIDATING: '校验字段',
  VERIFYING: '试跑验证',
}

type StageState = 'done' | 'active' | 'failed' | 'pending'

interface StageItem {
  key: string
  label: string
  state: StageState
}

const stageItems = computed<StageItem[]>(() => {
  if (props.stages.length === 0) {
    // 第一个 stage 事件还没到：显示一个「正在准备」，避免界面空白
    return [{ key: 'PREPARING', label: '正在准备', state: props.failed ? 'failed' : 'active' }]
  }
  return props.stages.map((stage, index) => {
    const isLast = index === props.stages.length - 1
    return {
      key: `${stage}-${index}`,
      label: STAGE_LABELS[stage] ?? stage,
      state: isLast ? (props.failed ? 'failed' : 'active') : 'done',
    }
  })
})

const elapsedText = computed<string>(() => formatElapsed(props.elapsedMs))
</script>

<template>
  <div class="stage-progress" role="status" aria-live="polite">
    <div class="stage-list">
      <div
        v-for="(item, index) in stageItems"
        :key="item.key"
        class="stage-item"
        :class="[`is-${item.state}`, { 'is-last': index === stageItems.length - 1 }]"
      >
        <span class="stage-icon">
          <el-icon v-if="item.state === 'done'"><CircleCheckFilled /></el-icon>
          <el-icon v-else-if="item.state === 'active'" class="is-loading"><Loading /></el-icon>
          <el-icon v-else-if="item.state === 'failed'"><CircleCloseFilled /></el-icon>
          <el-icon v-else><MoreFilled /></el-icon>
        </span>
        <span class="stage-label">{{ item.label }}</span>
        <span v-if="index < stageItems.length - 1" class="stage-line" aria-hidden="true" />
      </div>
    </div>
    <span class="stage-elapsed">已用时 {{ elapsedText }}</span>
  </div>
</template>

<style scoped>
.stage-progress {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.stage-list {
  display: flex;
  align-items: center;
  flex: 1 1 auto;
  min-width: 0;
  flex-wrap: wrap;
  row-gap: 6px;
}

.stage-item {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--sqlgen-text-muted);
  font-size: 13px;
  white-space: nowrap;
}

.stage-icon {
  display: inline-flex;
  align-items: center;
  font-size: 16px;
}

.stage-item.is-done {
  color: var(--el-color-success);
}

.stage-item.is-active {
  color: var(--sqlgen-accent);
  font-weight: 600;
}

.stage-item.is-failed {
  color: var(--el-color-danger);
  font-weight: 600;
}

.stage-line {
  display: inline-block;
  width: 28px;
  height: 1px;
  margin: 0 8px;
  background: var(--sqlgen-border);
}

.stage-item.is-done .stage-line {
  background: var(--el-color-success-light-5);
}

.stage-elapsed {
  flex: 0 0 auto;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
  font-variant-numeric: tabular-nums;
}
</style>
