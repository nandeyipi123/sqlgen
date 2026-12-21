<script setup lang="ts">
// 404 页：路由兜底
import { useRouter } from 'vue-router'

const router = useRouter()
</script>

<template>
  <div class="not-found">
    <el-result icon="warning" title="页面不存在" sub-title="地址可能输错了，或该页面已被移除">
      <template #extra>
        <el-button type="primary" @click="router.push('/chat')">返回智能问答</el-button>
        <el-button @click="router.push('/login')">返回登录页</el-button>
      </template>
    </el-result>
  </div>
</template>

<style scoped>
.not-found {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 24px;
  background: var(--sqlgen-bg);
}
</style>
