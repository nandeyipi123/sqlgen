<script setup lang="ts">
/**
 * 表中文名行内编辑（M25）
 * 展示态：中文名 + EditPen 图标；点图标原地输入，Enter/保存按钮提交，Esc/取消放弃。
 * 失焦不自动保存（必须显式保存），保存成功 emit updated。
 */
import { nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Check, Close, EditPen } from '@element-plus/icons-vue'

import { updateDictTableName } from '@/api/admin'
import { toErrorMessage } from '@/api/http'
import type { AdminDictTable } from '@/api/types'

const props = withDefaults(
  defineProps<{
    table: Pick<AdminDictTable, 'id' | 'tableName' | 'businessName'>
    size?: 'small' | 'default'
  }>(),
  { size: 'small' },
)

const emit = defineEmits<{
  (event: 'updated', table: AdminDictTable): void
}>()

const editing = ref(false)
const saving = ref(false)
const draft = ref(props.table.businessName ?? '')
const inputRef = ref<{ focus: () => void; select: () => void } | null>(null)

const displayName = (): string => {
  const value = props.table.businessName ?? ''
  return value !== '' ? value : '未命名'
}

watch(
  () => props.table.businessName,
  (value) => {
    if (!editing.value) draft.value = value ?? ''
  },
)

async function startEdit(): Promise<void> {
  if (saving.value) return
  draft.value = props.table.businessName ?? ''
  editing.value = true
  await nextTick()
  inputRef.value?.focus()
  inputRef.value?.select()
}

function cancelEdit(): void {
  if (saving.value) return
  editing.value = false
  draft.value = props.table.businessName ?? ''
}

async function save(): Promise<void> {
  if (saving.value) return
  const nextName = draft.value.trim()
  if (nextName === '') {
    ElMessage.warning('表中文名不能为空')
    return
  }
  if (nextName === (props.table.businessName ?? '')) {
    editing.value = false
    return
  }
  saving.value = true
  try {
    const updated = await updateDictTableName(props.table.id, nextName)
    ElMessage.success('表中文名已更新')
    editing.value = false
    emit('updated', updated)
  } catch (error) {
    ElMessage.error(toErrorMessage(error, '修改失败'))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <span class="inline-table-name">
    <template v-if="editing">
      <span class="inline-edit" @click.stop @keydown.stop>
        <el-input
          ref="inputRef"
          v-model="draft"
          :size="size"
          maxlength="64"
          show-word-limit
          class="inline-input"
          placeholder="请输入表中文名"
          @keydown.enter.prevent="save"
          @keydown.esc.prevent="cancelEdit"
        />
        <el-button
          :size="size"
          type="primary"
          :icon="Check"
          :loading="saving"
          title="保存"
          @click.stop="save"
        />
        <el-button :size="size" :icon="Close" :disabled="saving" title="取消" @click.stop="cancelEdit" />
      </span>
    </template>
    <template v-else>
      <span class="inline-name" :class="{ 'is-empty': (table.businessName ?? '') === '' }" :title="displayName()">
        {{ displayName() }}
      </span>
      <el-button
        link
        type="primary"
        :size="size"
        :icon="EditPen"
        title="修改表中文名"
        class="inline-edit-btn"
        @click.stop="startEdit"
      />
    </template>
  </span>
</template>

<style scoped>
.inline-table-name {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
}

.inline-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.inline-name.is-empty {
  color: var(--sqlgen-text-muted);
}

.inline-edit-btn {
  flex: 0 0 auto;
}

.inline-edit {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-width: 220px;
}

.inline-input {
  width: 200px;
}
</style>
