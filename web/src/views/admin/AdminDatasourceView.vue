<script setup lang="ts">
/**
 * 数据源管理（docs/04 §5.1）
 * 列表 / 新建 / 编辑 / 删除 / 测试连接（只读校验）/ 同步字典。
 */
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Connection, DocumentAdd, Plus, Refresh, Upload } from '@element-plus/icons-vue'

import {
  createDatasource,
  deleteDatasource,
  getDatasources,
  importDdl,
  previewDdlImport,
  syncDict,
  testDatasource,
  updateDatasource,
} from '@/api/admin'
import { isApiNotFound, toErrorMessage } from '@/api/http'
import type { Datasource, DatasourcePayload, DatasourceTestResult, DdlPreviewResult } from '@/api/types'

const pending = ref(false)
const loading = ref(false)
const datasources = ref<Datasource[]>([])
const syncingId = ref<number | null>(null)

/** 新建 / 编辑弹窗 */
const formDialog = ref({
  visible: false,
  saving: false,
  isEdit: false,
  editId: 0,
  form: {
    name: '',
    jdbcUrl: '',
    username: '',
    password: '',
    dbSchema: '',
  } as DatasourcePayload,
})

/** 测试连接结果弹窗 */
const testDialog = ref({
  visible: false,
  loading: false,
  name: '',
  result: null as DatasourceTestResult | null,
})

/** DDL 导入弹窗（M19） */
const ddlDialog = ref({
  visible: false,
  datasourceId: 0,
  datasourceName: '',
  ddl: '',
  previewing: false,
  importing: false,
  preview: null as DdlPreviewResult | null,
  unavailable: false,
})

function handleError(error: unknown, action: string): void {
  if (isApiNotFound(error)) {
    pending.value = true
    return
  }
  ElMessage.error(toErrorMessage(error, `${action}失败，请稍后重试`))
}

async function loadDatasources(): Promise<void> {
  loading.value = true
  try {
    datasources.value = await getDatasources()
    pending.value = false
  } catch (error) {
    handleError(error, '加载数据源')
  } finally {
    loading.value = false
  }
}

function openCreateDialog(): void {
  formDialog.value.isEdit = false
  formDialog.value.editId = 0
  formDialog.value.form = {
    name: '',
    jdbcUrl: 'mysql+pymysql://用户名:密码@127.0.0.1:3306/库名?charset=utf8mb4',
    username: '',
    password: '',
    dbSchema: '',
  }
  formDialog.value.visible = true
}

function openEditDialog(item: Datasource): void {
  formDialog.value.isEdit = true
  formDialog.value.editId = item.id
  formDialog.value.form = {
    name: item.name,
    jdbcUrl: item.jdbcUrl,
    username: item.username,
    password: '',
    dbSchema: item.dbSchema,
  }
  formDialog.value.visible = true
}

function validateForm(): boolean {
  const form = formDialog.value.form
  if (form.name.trim() === '') {
    ElMessage.warning('数据源名称不能为空')
    return false
  }
  if (form.jdbcUrl.trim() === '') {
    ElMessage.warning('连接串不能为空')
    return false
  }
  if (form.username.trim() === '') {
    ElMessage.warning('数据库账号不能为空')
    return false
  }
  if (!formDialog.value.isEdit && form.password.trim() === '') {
    ElMessage.warning('数据库密码不能为空')
    return false
  }
  if (form.dbSchema.trim() === '') {
    ElMessage.warning('数据库名不能为空')
    return false
  }
  return true
}

async function submitForm(): Promise<void> {
  if (!validateForm()) return
  formDialog.value.saving = true
  try {
    const payload: DatasourcePayload = {
      name: formDialog.value.form.name.trim(),
      jdbcUrl: formDialog.value.form.jdbcUrl.trim(),
      username: formDialog.value.form.username.trim(),
      password: formDialog.value.form.password,
      dbSchema: formDialog.value.form.dbSchema.trim(),
    }
    if (formDialog.value.isEdit) {
      await updateDatasource(formDialog.value.editId, payload)
      ElMessage.success('数据源已保存（密码留空表示不修改）')
    } else {
      await createDatasource(payload)
      ElMessage.success('数据源已创建')
    }
    formDialog.value.visible = false
    await loadDatasources()
  } catch (error) {
    handleError(error, '保存数据源')
  } finally {
    formDialog.value.saving = false
  }
}

async function handleTest(item: Datasource): Promise<void> {
  testDialog.value.visible = true
  testDialog.value.loading = true
  testDialog.value.name = item.name
  testDialog.value.result = null
  try {
    testDialog.value.result = await testDatasource(item.id)
  } catch (error) {
    testDialog.value.visible = false
    handleError(error, '测试连接')
  } finally {
    testDialog.value.loading = false
  }
}

async function handleSync(item: Datasource): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `将读取业务库 information_schema 并同步表 / 字段元数据，不会覆盖已人工填写的中文名。\n确定同步「${item.name}」吗？`,
      '同步字典',
      { type: 'warning', confirmButtonText: '开始同步', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  syncingId.value = item.id
  try {
    const result = await syncDict(item.id)
    await ElMessageBox.alert(
      `表数量：${result.tables} 张\n字段数量：${result.columns} 个\n耗时：${(result.elapsedMs / 1000).toFixed(1)} 秒\n\n已填写的字段中文名不会被覆盖。`,
      '字典同步完成',
      { confirmButtonText: '知道了' },
    )
    await loadDatasources()
  } catch (error) {
    handleError(error, '同步字典')
  } finally {
    syncingId.value = null
  }
}

function openDdlDialog(item: Datasource): void {
  ddlDialog.value.datasourceId = item.id
  ddlDialog.value.datasourceName = item.name
  ddlDialog.value.ddl = ''
  ddlDialog.value.preview = null
  ddlDialog.value.unavailable = false
  ddlDialog.value.visible = true
}

async function handleDdlPreview(): Promise<void> {
  const ddl = ddlDialog.value.ddl.trim()
  if (ddl === '') {
    ElMessage.warning('请先粘贴单表 DDL')
    return
  }
  ddlDialog.value.previewing = true
  ddlDialog.value.unavailable = false
  try {
    const result = await previewDdlImport(ddlDialog.value.datasourceId, ddl)
    if (!result.available) {
      ddlDialog.value.unavailable = true
      ddlDialog.value.preview = null
      return
    }
    ddlDialog.value.preview = result.data
  } catch (error) {
    handleError(error, '解析 DDL')
  } finally {
    ddlDialog.value.previewing = false
  }
}

async function handleDdlImport(): Promise<void> {
  const ddl = ddlDialog.value.ddl.trim()
  if (ddl === '') return
  ddlDialog.value.importing = true
  try {
    const result = await importDdl(ddlDialog.value.datasourceId, ddl)
    if (!result.available || result.data === null) {
      ElMessage.warning('DDL 导入接口开发中，稍后再试')
      return
    }
    ElMessage.success(`已导入表 ${result.data.tableName}（${result.data.columnCount} 个字段），并已纳入核心池`)
    ddlDialog.value.visible = false
    await loadDatasources()
  } catch (error) {
    handleError(error, '导入表结构')
  } finally {
    ddlDialog.value.importing = false
  }
}

async function handleDelete(item: Datasource): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `确定删除数据源「${item.name}」吗？删除后需要重新配置并同步字典。`,
      '删除数据源',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    await deleteDatasource(item.id)
    ElMessage.success('数据源已删除')
    await loadDatasources()
  } catch (error) {
    handleError(error, '删除数据源')
  }
}

onMounted(() => {
  void loadDatasources()
})
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2 class="page-title">数据源</h2>
        <p class="page-subtitle">配置业务库只读连接；同步字典后，字段中文名与枚举值会参与 SQL 生成。</p>
      </div>
      <div class="header-actions">
        <el-button :icon="Refresh" :loading="loading" @click="loadDatasources">刷新</el-button>
        <el-button type="primary" :icon="Plus" @click="openCreateDialog">新建数据源</el-button>
      </div>
    </div>

    <el-alert
      v-if="pending"
      class="pending-alert"
      type="info"
      show-icon
      :closable="false"
      title="接口开发中"
      description="数据源接口尚未上线，页面已按 docs/04 §5.1 契约实现，接口就绪后刷新即可。"
    />

    <el-card shadow="never">
      <el-table v-loading="loading" :data="datasources" border size="small" empty-text="还没有配置数据源">
        <el-table-column prop="name" label="名称" min-width="140">
          <template #default="{ row }">
            <div class="ds-name">
              <span>{{ row.name }}</span>
              <el-tag v-if="row.isDefault" size="small" type="success" effect="plain">默认</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="连接串" min-width="260">
          <template #default="{ row }">
            <el-tooltip :content="row.jdbcUrl" placement="top">
              <span class="mono jdbc-url">{{ row.jdbcUrl }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="账号 / 库名" width="200">
          <template #default="{ row }">
            <div class="account-cell">
              <span class="mono">{{ row.username }}</span>
              <span class="mono account-schema">{{ row.dbSchema }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="只读校验" width="100" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.readOnlyChecked" type="success" size="small" effect="plain">✔ 只读账号</el-tag>
            <el-tag v-else type="warning" size="small" effect="plain">未校验</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="最近同步" width="160">
          <template #default="{ row }">
            <span class="muted">{{ row.lastSyncAt !== null ? row.lastSyncAt : '从未同步' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="400" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" :icon="Connection" @click="handleTest(row as Datasource)">测试连接</el-button>
            <el-button
              link
              type="success"
              size="small"
              :icon="Upload"
              :loading="syncingId === row.id"
              @click="handleSync(row as Datasource)"
            >
              同步字典
            </el-button>
            <el-button link type="primary" size="small" :icon="DocumentAdd" @click="openDdlDialog(row as Datasource)">
              导入表结构
            </el-button>
            <el-button link size="small" @click="openEditDialog(row as Datasource)">编辑</el-button>
            <el-button link type="danger" size="small" @click="handleDelete(row as Datasource)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新建 / 编辑 -->
    <el-dialog
      v-model="formDialog.visible"
      :title="formDialog.isEdit ? '编辑数据源' : '新建数据源'"
      width="620px"
      destroy-on-close
    >
      <el-form label-width="96px">
        <el-form-item label="名称" required>
          <el-input v-model="formDialog.form.name" placeholder="例如：本地示例库" maxlength="40" />
        </el-form-item>
        <el-form-item label="连接串" required>
          <el-input
            v-model="formDialog.form.jdbcUrl"
            type="textarea"
            :rows="2"
            class="mono"
            placeholder="mysql+pymysql://用户名:密码@127.0.0.1:3306/库名?charset=utf8mb4"
          />
        </el-form-item>
        <el-form-item label="账号" required>
          <el-input v-model="formDialog.form.username" placeholder="只读账号，例如 sqlgen_ro" />
        </el-form-item>
        <el-form-item label="密码" :required="!formDialog.isEdit">
          <el-input
            v-model="formDialog.form.password"
            type="password"
            show-password
            :placeholder="formDialog.isEdit ? '留空表示不修改密码' : '请输入数据库密码'"
          />
        </el-form-item>
        <el-form-item label="库名" required>
          <el-input v-model="formDialog.form.dbSchema" placeholder="例如：demo_marketing" />
        </el-form-item>
      </el-form>
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="请使用只读账号"
        description="系统只用该账号执行 SELECT 试跑；保存后可在列表点【测试连接】确认账号是否只读。"
      />
      <template #footer>
        <el-button @click="formDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="formDialog.saving" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 导入表结构（DDL，M19） -->
    <el-dialog v-model="ddlDialog.visible" title="导入表结构（DDL）" width="720px" :close-on-click-modal="false">
      <el-alert
        class="ddl-alert"
        type="info"
        show-icon
        :closable="false"
        title="导入后会：① 在本地结构库建表 ② 写入字段字典 ③ 直接纳入核心池（模型可见）"
        description="仅支持单表 CREATE TABLE 语句；导入前请先用【解析预览】确认表名、字段和警告。"
      />

      <el-form label-width="90px">
        <el-form-item label="目标数据源">
          <span>{{ ddlDialog.datasourceName }}</span>
        </el-form-item>
        <el-form-item label="DDL" required>
          <el-input
            v-model="ddlDialog.ddl"
            type="textarea"
            :rows="9"
            class="mono ddl-input"
            placeholder="CREATE TABLE m_a_xxx (
  id bigint NOT NULL COMMENT '主键',
  ...
) ENGINE=InnoDB COMMENT='表注释';"
          />
        </el-form-item>
      </el-form>

      <el-alert
        v-if="ddlDialog.unavailable"
        class="ddl-alert"
        type="warning"
        show-icon
        :closable="false"
        title="DDL 导入接口开发中"
        description="后端接口上线后即可解析预览并导入；当前不会白屏。"
      />

      <template v-if="ddlDialog.preview !== null">
        <el-divider content-position="left">解析预览</el-divider>
        <el-descriptions :column="4" border size="small" class="ddl-desc">
          <el-descriptions-item label="表名">{{ ddlDialog.preview.tableName }}</el-descriptions-item>
          <el-descriptions-item label="表注释">{{ ddlDialog.preview.tableComment !== null ? ddlDialog.preview.tableComment : '—' }}</el-descriptions-item>
          <el-descriptions-item label="字段数">{{ ddlDialog.preview.columns.length }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="ddlDialog.preview.tableExists || ddlDialog.preview.isDict ? 'warning' : 'success'" size="small" effect="plain">
              {{ ddlDialog.preview.tableExists || ddlDialog.preview.isDict ? '已存在（将覆盖/更新）' : '新表' }}
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>

        <el-alert
          v-if="ddlDialog.preview.warnings.length > 0"
          class="ddl-alert"
          type="warning"
          show-icon
          :closable="false"
          title="解析警告"
        >
          <template #default>
            <p v-for="(warning, index) in ddlDialog.preview.warnings" :key="index" class="ddl-warning">
              ● {{ warning }}
            </p>
          </template>
        </el-alert>

        <el-table :data="ddlDialog.preview.columns.slice(0, 10)" size="small" border max-height="260">
          <el-table-column prop="columnName" label="字段名" width="180">
            <template #default="{ row }"><span class="mono">{{ row.columnName }}</span></template>
          </el-table-column>
          <el-table-column prop="dataType" label="类型" width="150" />
          <el-table-column label="可空" width="80" align="center">
            <template #default="{ row }">{{ row.nullable === true ? '是' : row.nullable === false ? '否' : '—' }}</template>
          </el-table-column>
          <el-table-column label="中文名" min-width="200">
            <template #default="{ row }">{{ row.comment !== null && row.comment !== '' ? row.comment : '—' }}</template>
          </el-table-column>
        </el-table>
        <p v-if="ddlDialog.preview.columns.length > 10" class="ddl-more">
          仅预览前 10 个字段，共 {{ ddlDialog.preview.columns.length }} 个
        </p>
      </template>

      <template #footer>
        <el-button @click="ddlDialog.visible = false">取消</el-button>
        <el-button :loading="ddlDialog.previewing" @click="handleDdlPreview">解析预览</el-button>
        <el-button
          type="primary"
          :loading="ddlDialog.importing"
          :disabled="ddlDialog.preview === null"
          @click="handleDdlImport"
        >
          确认导入
        </el-button>
      </template>
    </el-dialog>

    <!-- 测试连接结果 -->
    <el-dialog v-model="testDialog.visible" title="测试连接" width="480px">
      <div v-loading="testDialog.loading" class="test-body">
        <template v-if="testDialog.result !== null">
          <el-result
            :icon="testDialog.result.ok ? 'success' : 'error'"
            :title="testDialog.result.ok ? '连接成功' : '连接失败'"
            :sub-title="testDialog.name"
          >
            <template #extra>
              <el-descriptions :column="1" border size="small" class="test-desc">
                <el-descriptions-item label="数据库版本">{{ testDialog.result.version }}</el-descriptions-item>
                <el-descriptions-item label="只读校验">
                  <el-tag v-if="testDialog.result.readOnly" type="success" size="small" effect="plain">
                    ✔ 只读账号
                  </el-tag>
                  <el-tag v-else type="danger" size="small" effect="plain">⚠ 非只读账号，存在写权限风险</el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="返回信息">{{ testDialog.result.message }}</el-descriptions-item>
              </el-descriptions>
            </template>
          </el-result>
        </template>
      </div>
      <template #footer>
        <el-button @click="testDialog.visible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pending-alert {
  margin-bottom: 16px;
}

.ds-name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
}

.jdbc-url {
  display: inline-block;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--sqlgen-text-secondary);
  font-size: 12px;
}

.muted {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.account-cell {
  display: flex;
  flex-direction: column;
  line-height: 1.5;
}

.account-schema {
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.ddl-alert {
  margin-bottom: 12px;
}

.ddl-input :deep(textarea) {
  font-family: var(--sqlgen-font-mono);
  font-size: 12px;
}

.ddl-desc {
  width: 100%;
}

.ddl-warning {
  margin: 2px 0;
  line-height: 1.5;
}

.ddl-more {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--sqlgen-text-muted);
}

.test-body {
  min-height: 120px;
}

.test-desc {
  width: 100%;
  text-align: left;
}
</style>
