<script setup lang="ts">
/**
 * 知识库切换下拉（前台顶栏 / 管理端顶栏共用）
 * 会话已建立时切换会提示「先新建会话」，因为追问不能换库。
 */
import { computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'

import { useKnowledgeStore } from '@/stores/knowledge'

const props = withDefaults(
  defineProps<{
    size?: 'small' | 'default'
    width?: string
  }>(),
  {
    size: 'small',
    width: '230px',
  },
)

const kb = useKnowledgeStore()

const value = computed<number>({
  get: () => kb.currentKbId,
  set: (next: number) => {
    if (!kb.trySwitchKb(next)) {
      const lock = kb.sessionLock
      ElMessage.warning(
        `当前会话已绑定知识库「${kb.kbName(lock?.kbId)}」，请先点【新建会话】再切换知识库`,
      )
    }
  },
})

onMounted(() => {
  void kb.load()
})
</script>

<template>
  <el-select
    v-model="value"
    class="kb-select"
    :size="props.size"
    :style="{ width: props.width }"
    :loading="kb.loading"
    :title="kb.error !== '' ? kb.error : '切换知识库：只对新会话生效；追问不能换库'"
    placeholder="选择知识库"
  >
    <el-option
      v-for="item in kb.list"
      :key="item.id"
      :value="item.id"
      :label="`${item.displayName}（${item.poolTableCount} 张表）`"
    >
      <div class="kb-option">
        <span class="kb-name">{{ item.displayName }}</span>
        <span class="kb-meta">{{ item.poolTableCount }} 张表{{ item.isDefault ? ' · 默认' : '' }}</span>
      </div>
    </el-option>
  </el-select>
</template>

<style scoped>
.kb-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.kb-name {
  font-size: 13px;
}

.kb-meta {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}
</style>
