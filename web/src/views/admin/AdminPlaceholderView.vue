<script setup lang="ts">
// 管理端占位页：M4 实现，路由可达不报错
import PagePlaceholder from '@/components/PagePlaceholder.vue'

defineProps<{
  title: string
  description: string
  milestone: string
}>()
</script>

<template>
  <div class="admin-placeholder">
    <PagePlaceholder :title="title" :description="description" :milestone="milestone" />
  </div>
</template>

<style scoped>
.admin-placeholder {
  padding: 0;
}
</style>
