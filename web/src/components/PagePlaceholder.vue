<script setup lang="ts">
// 占位页组件：M1 只搭骨架，具体页面在 M2/M3 实现，避免写死假数据
import { Monitor } from '@element-plus/icons-vue'

defineProps<{
  /** 页面标题 */
  title: string
  /** 功能说明 */
  description: string
  /** 计划实现的里程碑 */
  milestone: string
}>()
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">{{ title }}</h2>
        <p class="page-subtitle">{{ description }}</p>
      </div>
      <el-tag type="info" effect="plain">开发中 · {{ milestone }}</el-tag>
    </div>

    <el-card shadow="never" class="placeholder-card">
      <el-empty description="该页面仍是占位空壳，功能将在后续里程碑实现">
        <template #image>
          <el-icon class="placeholder-icon"><Monitor /></el-icon>
        </template>
        <slot />
      </el-empty>
    </el-card>
  </div>
</template>

<style scoped>
.placeholder-card {
  min-height: 360px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.placeholder-icon {
  font-size: 64px;
  color: var(--el-text-color-placeholder);
}
</style>
