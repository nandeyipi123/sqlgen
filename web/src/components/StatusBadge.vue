<script setup lang="ts">
/**
 * 执行状态徽章（docs/04 §3.1 execStatus 四态 + §6.10 低置信度提醒）
 * - OK        绿色「已验证」
 * - ERROR     橙色「执行报错」
 * - SKIPPED   灰色「未验证」
 * - UNVERIFIED 蓝色「待验证」
 * confidence < 0.5 时额外显示橙色「置信度较低，请核对」。
 */
import { computed } from 'vue'
import { WarningFilled } from '@element-plus/icons-vue'

import type { ExecStatus } from '@/api/types'
import { formatConfidence } from '@/utils/format'

const props = defineProps<{
  /** 失败消息可能没有执行状态（M31），显示「状态未知」 */
  execStatus: ExecStatus | null | undefined
  /** 模型置信度 0~1，可为空 */
  confidence?: number | null
}>()

type TagType = 'success' | 'warning' | 'info' | 'primary'

interface BadgeConfig {
  text: string
  type: TagType
}

const badge = computed<BadgeConfig>(() => {
  switch (props.execStatus) {
    case 'OK':
      return { text: '已验证', type: 'success' }
    case 'ERROR':
      return { text: '执行报错', type: 'warning' }
    case 'SKIPPED':
      return { text: '未验证', type: 'info' }
    case 'UNVERIFIED':
      return { text: '待验证', type: 'primary' }
    case 'SCHEMA_OK':
      return { text: '结构已校验', type: 'primary' }
    default:
      return { text: '状态未知', type: 'info' }
  }
})

/** 契约 §6.10：confidence < 0.5 必须给出橙色提醒 */
const lowConfidence = computed<boolean>(
  () => typeof props.confidence === 'number' && props.confidence < 0.5,
)

const confidenceText = computed<string>(() => formatConfidence(props.confidence))
</script>

<template>
  <span class="status-badge">
    <el-tooltip :content="`模型置信度 ${confidenceText}`" placement="top">
      <el-tag :type="badge.type" effect="light" size="small">{{ badge.text }}</el-tag>
    </el-tooltip>
    <el-tag v-if="lowConfidence" type="warning" effect="plain" size="small" class="low-confidence">
      <el-icon><WarningFilled /></el-icon>
      置信度较低，请核对
    </el-tag>
  </span>
</template>

<style scoped>
.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.low-confidence {
  gap: 2px;
}
</style>
