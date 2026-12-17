<script setup lang="ts">
// 登录页：共享密码 + 使用人姓名；后端未启动时给出中文兜底提示，界面不卡死
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'

import { getHealth } from '@/api/health'
import { ApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref<FormInstance>()
const form = reactive({ operatorName: '', password: '' })
const rules: FormRules = {
  operatorName: [
    { required: true, message: '请输入使用人姓名', trigger: 'blur' },
    { max: 20, message: '姓名长度请控制在 20 字以内', trigger: 'blur' },
  ],
  password: [{ required: true, message: '请输入访问密码', trigger: 'blur' }],
}

const loading = ref(false)
const errorMessage = ref('')

/** 服务健康检测：backendDown = 后端连不上；llmConfigured = null 表示未知 */
const healthLoading = ref(false)
const backendDown = ref(false)
const llmConfigured = ref<boolean | null>(null)
const isDev = import.meta.env.DEV

/** 仅接受站内相对路径，避免 redirect 参数被利用做开放跳转 */
function resolveRedirect(): string {
  const raw = route.query.redirect
  if (
    typeof raw === 'string' &&
    raw.startsWith('/') &&
    !raw.startsWith('//') &&
    !raw.startsWith('/login') &&
    !raw.startsWith('/admin/login')
  ) {
    return raw
  }
  return '/chat'
}

function toErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return '登录失败，请稍后重试'
}

async function checkHealth(): Promise<void> {
  healthLoading.value = true
  try {
    const result = await getHealth()
    backendDown.value = false
    llmConfigured.value = result.llmConfigured
  } catch {
    // 后端没启动 / 代理不通：显示兜底提示，不影响用户填表
    backendDown.value = true
    llmConfigured.value = null
  } finally {
    healthLoading.value = false
  }
}

async function handleSubmit(): Promise<void> {
  if (formRef.value === undefined) return
  const valid: boolean = await formRef.value.validate().catch(() => false)
  if (!valid) return

  errorMessage.value = ''
  loading.value = true
  try {
    await auth.login(form.password, form.operatorName.trim())
    ElMessage.success(`欢迎回来，${auth.operatorName}`)
    await router.replace(resolveRedirect())
  } catch (error) {
    // 密码错误 / 服务异常 / 网络不通：都展示后端或兜底的中文文案
    errorMessage.value = toErrorMessage(error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void checkHealth()
})
</script>

<template>
  <div class="login-page">
    <div class="login-shell">
      <section class="login-intro">
        <div class="intro-brand">
          <span class="brand-mark">SQL</span>
          <div>
            <h1>SQLGen 智能取数</h1>
            <p>电力营销 · 售后运维内部工具</p>
          </div>
        </div>
        <p class="intro-lead">用一句中文描述你要的数据，直接拿到可运行的 SQL。</p>
        <ul class="intro-points">
          <li><strong>说人话生成</strong>：自动匹配表结构与口径，生成 MySQL 查询</li>
          <li><strong>只读试跑验证</strong>：先跑一遍确认可执行，再展示前 10 行数据</li>
          <li><strong>追问修订</strong>：接着上一轮改条件，不用说完整需求</li>
          <li><strong>问题审查闭环</strong>：结果不符一键标记待优化，由管理员核验沉淀范例，越用越准</li>
        </ul>
      </section>

      <section class="login-panel">
        <h2 class="panel-title">登录系统</h2>
        <p class="panel-subtitle">部门共享密码 + 你的姓名（用于历史记录与统计）</p>

        <el-alert
          v-if="backendDown"
          class="login-alert"
          type="warning"
          show-icon
          :closable="false"
          title="无法连接服务，请确认后端已启动"
          description="请确认后端已在 127.0.0.1:8080 启动；本页仍可正常填写，服务恢复后即可登录。"
        />
        <el-alert
          v-else-if="llmConfigured === false"
          class="login-alert"
          type="warning"
          show-icon
          :closable="false"
          title="未配置大模型，生成功能不可用"
          description="后端已连接，但缺少环境变量 DEEPSEEK_API_KEY，请联系管理员配置。"
        />

        <el-form
          ref="formRef"
          class="login-form"
          :model="form"
          :rules="rules"
          label-position="top"
          size="large"
          @submit.prevent="handleSubmit"
        >
          <el-form-item label="使用人姓名" prop="operatorName">
            <el-input
              v-model="form.operatorName"
              :prefix-icon="User"
              placeholder="请输入你的姓名"
              maxlength="20"
              clearable
              autocomplete="username"
            />
          </el-form-item>
          <el-form-item label="访问密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              show-password
              :prefix-icon="Lock"
              placeholder="请输入部门共享密码"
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
            进入系统
          </el-button>
        </el-form>

        <div class="login-footer">
          <el-button link :loading="healthLoading" @click="checkHealth">重新检测服务</el-button>
          <span class="footer-hint">忘记密码请联系管理员</span>
          <router-link v-if="isDev" class="dev-link" to="/dev/sse">SSE 客户端自测</router-link>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px 24px;
  background:
    radial-gradient(circle at 15% 15%, #e8f0fc 0, transparent 45%),
    radial-gradient(circle at 85% 85%, #eef3ea 0, transparent 45%),
    var(--sqlgen-bg);
}

.login-shell {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 420px;
  gap: 48px;
  align-items: center;
  width: 100%;
  max-width: 1040px;
}

.login-intro {
  max-width: 520px;
}

.intro-brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: 13px;
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  box-shadow: 0 6px 18px rgb(37 99 235 / 28%);
  color: #fff;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.intro-brand h1 {
  margin: 0;
  font-size: 24px;
  letter-spacing: 0.5px;
}

.intro-brand p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--sqlgen-text-muted);
}

.intro-lead {
  margin: 28px 0 20px;
  font-size: 16px;
  line-height: 1.7;
  color: var(--sqlgen-text-secondary);
}

.intro-points {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 12px;
}

.intro-points li {
  position: relative;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--sqlgen-text-secondary);
}

.intro-points li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--sqlgen-accent);
}

.intro-points strong {
  color: var(--sqlgen-text);
  margin-right: 6px;
}

.login-panel {
  background: var(--sqlgen-panel);
  border: 1px solid var(--sqlgen-border);
  border-radius: 16px;
  box-shadow: 0 14px 36px rgb(15 23 42 / 8%);
  padding: 34px 34px 26px;
}

.panel-title {
  margin: 0;
  font-size: 20px;
}

.panel-subtitle {
  margin: 6px 0 20px;
  font-size: 13px;
  color: var(--sqlgen-text-muted);
}

.login-alert {
  margin-bottom: 16px;
}

.login-form :deep(.el-form-item) {
  margin-bottom: 18px;
}

.login-error {
  margin-bottom: 16px;
}

.login-submit {
  width: 100%;
  margin-top: 4px;
}

.login-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--sqlgen-border);
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.footer-hint {
  flex: 1;
  text-align: right;
}

.dev-link {
  font-size: 12px;
}

@media (max-width: 900px) {
  .login-shell {
    grid-template-columns: minmax(0, 1fr);
    max-width: 460px;
    gap: 28px;
  }

  .login-intro {
    display: none;
  }
}
</style>
