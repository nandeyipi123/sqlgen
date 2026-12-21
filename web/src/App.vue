<script setup lang="ts">
// 根组件：统一注入 Element Plus 中文语言包（分页、日期、空状态等文案全中文）
import zhCn from 'element-plus/es/locale/lang/zh-cn'
</script>

<template>
  <el-config-provider :locale="zhCn">
    <router-view />
  </el-config-provider>
</template>
