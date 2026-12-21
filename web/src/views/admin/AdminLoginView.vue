<script setup lang="ts">
// 管理员登录：独立密码 → adminToken（10h），未验证不能进入 /admin/**
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Lock } from '@element-plus/icons-vue'

import { ApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref<FormInstance>()
const form = reactive({ password: '' })
const rules: FormRules = {
  password: [{ required: true, message: '请输入管理员密码', trigger: 'blur' }],
}

const loading = ref(false)
const errorMessage = ref('')

/** 只接受 /admin 开头的站内路径 */
function resolveRedirect(): string {
  const raw = route.query.redirect
  if (typeof raw === 'string' && raw.startsWith('/admin') && !raw.startsWith('//')) return raw
  return '/admin'
}

function toErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return '验证失败，请稍后重试'
}

async function handleSubmit(): Promise<void> {
  if (formRef.value === undefined) return
  const valid: boolean = await formRef.value.validate().catch(() => false)
  if (!valid) return

  errorMessage.value = ''
  loading.value = true
  try {
    await auth.adminLogin(form.password)
    ElMessage.success('管理员验证通过')
    await router.replace(resolveRedirect())
  } catch (error) {
    errorMessage.value = toErrorMessage(error)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="admin-login-page">
    <div class="admin-login-panel">
      <div class="panel-brand">
        <span class="brand-mark">SQL</span>
        <div>
          <h1>管理后台</h1>
          <p>SQLGen 知识库与系统配置</p>
        </div>
      </div>

      <el-alert
        class="panel-alert"
        type="info"
        show-icon
        :closable="false"
        title="需要管理员密码"
        description="管理员密码与前台共享密码不同，请联系系统负责人获取。"
      />

      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" size="large" @submit.prevent="handleSubmit">
        <el-form-item label="管理员密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            :prefix-icon="Lock"
            placeholder="请输入管理员密码"
            autocomplete="current-password"
          />
        </el-form-item>

        <el-alert
          v-if="errorMessage !== ''"
          class="login-error"
          type="error"
          show-icon
          :closable="false"
          :title="errorMessage"
        />

        <el-button class="login-submit" type="primary" native-type="submit" :loading="loading">
          验证并进入
        </el-button>
      </el-form>

      <div class="panel-footer">
        <el-button link @click="router.push(auth.isLoggedIn ? '/chat' : '/login')">返回前台</el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background:
    radial-gradient(circle at 20% 20%, #dbeafe 0, transparent 45%),
    radial-gradient(circle at 80% 80%, #e2e8f0 0, transparent 45%),
    var(--sqlgen-bg);
}

.admin-login-panel {
  width: 100%;
  max-width: 410px;
  padding: 34px;
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: 16px;
  box-shadow: 0 14px 36px rgb(15 23 42 / 8%);
}

.panel-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 11px;
  background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
  box-shadow: 0 6px 16px rgb(15 23 42 / 22%);
  color: #fff;
  font-size: 14px;
  font-weight: 700;
}

.panel-brand h1 {
  margin: 0;
  font-size: 20px;
}

.panel-brand p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--sqlgen-text-muted);
}

.panel-alert {
  margin-bottom: 20px;
}

.login-error {
  margin-bottom: 16px;
}

.login-submit {
  width: 100%;
  margin-top: 4px;
}

.panel-footer {
  display: flex;
  justify-content: center;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px dashed var(--sqlgen-border);
}
</style>
