/**
 * 管理端接口（docs/04 §5，鉴权用 adminToken）
 *
 * 注意：后端 M3 实际实现里，字段字典的查询参数用的是 snake_case（table_name / review_status），
 * 而契约文档写的是 camelCase。为了两边都兼容，这里同时发送两种参数名（FastAPI 会忽略不认识的参数）。
 */

import { isApiNotFound, isUnsupportedParamError, request } from './http'
import type {
  AdminConfig,
  AdminConfigPayload,
  AdminDictColumn,
  AdminDictTable,
  AdminReviewFromMessagePayload,
  AdminReviewUpdatePayload,
  AdminReviewUpdateResult,
  AdminStats,
  AiSuggestResult,
  BatchReviewResult,
  Datasource,
  DatasourcePayload,
  DatasourceTestResult,
  DictSyncResult,
  EnumAiLabelResult,
  EnumItem,
  EnumSampleResult,
  EnumUpdatePayload,
  ExampleAiDescribeResult,
  ExampleCreatePayload,
  ExampleImportItem,
  ExampleImportResult,
  ExampleItem,
  ExampleRejectedItem,
  ChatLogItem,
  CodeItem,
  DdlColumnPreview,
  DdlImportResult,
  DdlPreviewResult,
  SyncTablePoolResult,
  CodeTypeCount,
  FieldCodesResult,
  ExampleUpdatePayload,
  ExecStatus,
  GlossaryItem,
  GlossaryPayload,
  OrgItem,
  OrgUpdatePayload,
  PagedList,
  ReviewStatus,
  SqlReviewItem,
  SqlReviewListResult,
  SqlReviewStatus,
  SqlReviewSummary,
  TableUpdatePayload,
  UpdateDictColumnPayload,
} from './types'

// ---------------------------------------------------------------------------
// 字段字典
// ---------------------------------------------------------------------------

/** 查询当前业务系统下的所有非空 schema（管理端） */
export async function getAdminSchemas(dsId?: number): Promise<string[]> {
  try {
    const params: Record<string, number> = {}
    if (dsId !== undefined) params.dsId = dsId
    const raw = await request<unknown>({
      url: '/admin/dict/schemas',
      method: 'get',
      params,
      silent: true,
    })
    if (Array.isArray(raw)) {
      return raw.filter((item): item is string => typeof item === 'string' && item.trim() !== '')
    }
    if (raw !== null && typeof raw === 'object') {
      const record = raw as Record<string, unknown>
      const list = Array.isArray(record.list) ? record.list : Array.isArray(record.schemas) ? record.schemas : []
      return list.filter((item): item is string => typeof item === 'string' && item.trim() !== '')
    }
    return []
  } catch (error) {
    if (isApiNotFound(error) || isUnsupportedParamError(error)) {
      return []
    }
    throw error
  }
}

export interface AdminDictTableQuery {
  page?: number
  size?: number
  keyword?: string
  reviewStatus?: ReviewStatus
  /** 业务系统 / 知识库 id */
  dsId?: number
  /** 所属库（多库业务系统筛选） */
  schemaName?: string
}

/** 表列表（含字段数与待审数） */
export function getAdminDictTables(query: AdminDictTableQuery = {}): Promise<PagedList<AdminDictTable>> {
  const { page = 1, size = 100, keyword, reviewStatus, dsId, schemaName } = query
  const params: Record<string, string | number> = { page, size }
  if (dsId !== undefined) params.dsId = dsId
  if (schemaName !== undefined && schemaName.trim() !== '') params.schemaName = schemaName.trim()
  if (keyword !== undefined && keyword !== '') params.keyword = keyword
  if (reviewStatus !== undefined) {
    params.reviewStatus = reviewStatus
    params.review_status = reviewStatus
  }
  return request<PagedList<AdminDictTable>>({
    url: '/admin/dict/tables',
    method: 'get',
    params,
    silent: true,
  })
}

export const getAdminTables = getAdminDictTables

export interface AdminDictColumnQuery {
  /** 不传则返回全部字段（用于枚举字段列表等跨表场景） */
  tableName?: string
  reviewStatus?: ReviewStatus
  /** 业务系统 / 知识库 id：M11 起不传默认示例库，审核页必须传 */
  dsId?: number
  /** 所属库（多库业务系统筛选） */
  schemaName?: string
  page?: number
  size?: number
}

/** 字段列表；兼容后端 snake_case 参数（P0 修复前 camelCase 会被忽略） */
export async function getAdminDictColumns(query: AdminDictColumnQuery = {}): Promise<PagedList<AdminDictColumn>> {
  const { tableName, reviewStatus, dsId, schemaName, page = 1, size = 500 } = query
  const baseParams: Record<string, string | number> = { page, size }
  if (tableName !== undefined && tableName !== '') {
    baseParams.tableName = tableName
    baseParams.table_name = tableName
  }
  if (schemaName !== undefined && schemaName.trim() !== '') {
    baseParams.schemaName = schemaName.trim()
  }
  if (reviewStatus !== undefined) {
    baseParams.reviewStatus = reviewStatus
    baseParams.review_status = reviewStatus
  }
  if (dsId !== undefined) {
    try {
      return await request<PagedList<AdminDictColumn>>({
        url: '/admin/dict/columns',
        method: 'get',
        params: { ...baseParams, dsId },
        silent: true,
      })
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[admin/dict] 后端暂不支持 dsId，已降级查询（可能混库）', error)
    }
  }
  return request<PagedList<AdminDictColumn>>({
    url: '/admin/dict/columns',
    method: 'get',
    params: baseParams,
    silent: true,
  })
}

export const getAdminColumns = getAdminDictColumns

/** 修改单个字段（中文名 / 审核状态 / 是否枚举） */
export function updateAdminDictColumn(id: number, payload: UpdateDictColumnPayload): Promise<AdminDictColumn> {
  return request<AdminDictColumn>({
    url: `/admin/dict/columns/${id}`,
    method: 'put',
    data: payload,
    silent: true,
  })
}

/** 批量通过 / 拒绝 */
export function batchReviewColumns(ids: number[], reviewStatus: ReviewStatus): Promise<BatchReviewResult> {
  return request<BatchReviewResult>({
    url: '/admin/dict/columns/batch-review',
    method: 'post',
    data: { ids, reviewStatus, review_status: reviewStatus },
    silent: true,
  })
}

/** AI 批量生成中文名草案（tableNames 为空 = 全部待审表） */
export function aiSuggestDict(tableNames?: string[]): Promise<AiSuggestResult> {
  const data: Record<string, string[]> = {}
  if (tableNames !== undefined && tableNames.length > 0) {
    data.tableNames = tableNames
    data.table_names = tableNames
  }
  return request<AiSuggestResult>({
    url: '/admin/dict/ai-suggest',
    method: 'post',
    data,
    // 大模型批量调用可能较慢，单独放宽超时
    timeout: 180_000,
    silent: true,
  })
}

// ---------------------------------------------------------------------------
// 数据源与同步
// ---------------------------------------------------------------------------

/** 数据源列表：兼容后端即将统一的 {list:[...]} 包装与旧的裸数组返回 */
export async function getDatasources(): Promise<Datasource[]> {
  const data = await request<Datasource[] | { list: Datasource[] }>({
    url: '/admin/datasources',
    method: 'get',
    silent: true,
  })
  return Array.isArray(data) ? data : data.list
}

export function createDatasource(payload: DatasourcePayload): Promise<Datasource> {
  return request<Datasource>({ url: '/admin/datasources', method: 'post', data: payload, silent: true })
}

export function updateDatasource(id: number, payload: DatasourcePayload): Promise<Datasource> {
  return request<Datasource>({ url: `/admin/datasources/${id}`, method: 'put', data: payload, silent: true })
}

export function deleteDatasource(id: number): Promise<void> {
  return request<void>({ url: `/admin/datasources/${id}`, method: 'delete', silent: true })
}

/** 测试连接（返回是否只读账号） */
export function testDatasource(id: number): Promise<DatasourceTestResult> {
  return request<DatasourceTestResult>({
    url: `/admin/datasources/${id}/test`,
    method: 'post',
    timeout: 30_000,
    silent: true,
  })
}

/** 同步字典（不会覆盖已填中文名） */
export function syncDict(dsId: number): Promise<DictSyncResult> {
  return request<DictSyncResult>({
    url: '/admin/dict/sync',
    method: 'post',
    data: { dsId, ds_id: dsId },
    timeout: 180_000,
    silent: true,
  })
}

// ---------------------------------------------------------------------------
// 系统配置与统计
// ---------------------------------------------------------------------------

export function getAdminConfig(): Promise<AdminConfig> {
  return request<AdminConfig>({ url: '/admin/config', method: 'get', silent: true })
}

export function updateAdminConfig(payload: AdminConfigPayload): Promise<AdminConfig> {
  return request<AdminConfig>({ url: '/admin/config', method: 'put', data: payload, silent: true })
}

export async function getAdminStats(dsId?: number): Promise<AdminStats> {
  if (dsId !== undefined) {
    try {
      return await request<AdminStats>({ url: '/admin/stats', method: 'get', params: { dsId }, silent: true })
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[admin/stats] 后端暂不支持 dsId，已降级为全局统计', error)
    }
  }
  return request<AdminStats>({ url: '/admin/stats', method: 'get', silent: true })
}

// ---------------------------------------------------------------------------
// 口径字典（docs/04 §5.4）
// ---------------------------------------------------------------------------

export interface GlossaryQuery {
  page?: number
  size?: number
  keyword?: string
}

export function getGlossaryList(query: GlossaryQuery = {}): Promise<PagedList<GlossaryItem>> {
  const { page = 1, size = 200, keyword } = query
  const params: Record<string, string | number> = { page, size }
  if (keyword !== undefined && keyword !== '') params.keyword = keyword
  return request<PagedList<GlossaryItem>>({ url: '/admin/glossary', method: 'get', params, silent: true })
}

export function createGlossary(payload: GlossaryPayload): Promise<GlossaryItem> {
  return request<GlossaryItem>({ url: '/admin/glossary', method: 'post', data: payload, silent: true })
}

/** 修改口径：只提交需要改的字段 */
export function updateGlossary(id: number, payload: Partial<GlossaryPayload>): Promise<GlossaryItem> {
  return request<GlossaryItem>({ url: `/admin/glossary/${id}`, method: 'put', data: payload, silent: true })
}

export function deleteGlossary(id: number): Promise<void> {
  return request<void>({ url: `/admin/glossary/${id}`, method: 'delete', silent: true })
}

// ---------------------------------------------------------------------------
// 范例库（docs/04 §5.5）
// ---------------------------------------------------------------------------

export interface ExampleQuery {
  page?: number
  size?: number
  keyword?: string
  domain?: string
  enabled?: boolean
  dsId?: number
}

export async function getExampleList(
  query: ExampleQuery = {},
): Promise<PagedList<ExampleItem> & { dsScoped: boolean }> {
  const { page = 1, size = 100, keyword, domain, enabled, dsId } = query
  const baseParams: Record<string, string | number | boolean> = { page, size }
  if (keyword !== undefined && keyword !== '') baseParams.keyword = keyword
  if (domain !== undefined && domain !== '') baseParams.domain = domain
  if (enabled !== undefined) baseParams.enabled = enabled
  if (dsId !== undefined) {
    try {
      const result = await request<PagedList<ExampleItem>>({
        url: '/admin/examples',
        method: 'get',
        params: { ...baseParams, dsId },
        silent: true,
      })
      return { ...result, dsScoped: true }
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[admin/examples] 后端暂不支持 dsId，已降级并按 SQL 表名前缀兜底过滤', error)
    }
  }
  const result = await request<PagedList<ExampleItem>>({
    url: '/admin/examples',
    method: 'get',
    params: baseParams,
    silent: true,
  })
  return { ...result, dsScoped: false }
}

export function createExample(payload: ExampleCreatePayload, dsId?: number): Promise<ExampleItem> {
  const data: Record<string, unknown> = { ...payload }
  if (dsId !== undefined) data.dsId = dsId
  return request<ExampleItem>({ url: '/admin/examples', method: 'post', data, silent: true })
}

/** 修改范例：只提交需要改的字段 */
export function updateExample(id: number, payload: ExampleUpdatePayload): Promise<ExampleItem> {
  return request<ExampleItem>({ url: `/admin/examples/${id}`, method: 'put', data: payload, silent: true })
}

export function deleteExample(id: number): Promise<void> {
  return request<void>({ url: `/admin/examples/${id}`, method: 'delete', silent: true })
}

/** 批量导入 SQL；兼容旧后端直接返回数组、新后端返回 {items, rejected, ...}（M29） */
export async function importExamples(sqlTexts: string[], dsId?: number): Promise<ExampleImportResult> {
  const data: Record<string, unknown> = { sqlTexts }
  if (dsId !== undefined) data.dsId = dsId
  const raw = await request<unknown>({
    url: '/admin/examples/import',
    method: 'post',
    data,
    timeout: 60_000,
    silent: true,
  })

  const normalizeRejected = (value: unknown): ExampleRejectedItem[] => {
    if (!Array.isArray(value)) return []
    return value.map((item) => {
      const record = item !== null && typeof item === 'object' ? (item as Record<string, unknown>) : {}
      return {
        sqlText: String(record.sqlText ?? record.sql_text ?? record.sql ?? ''),
        reason: String(record.reason ?? record.message ?? record.msg ?? '未提供原因'),
      }
    })
  }

  if (Array.isArray(raw)) {
    const items = raw as ExampleImportItem[]
    return {
      items,
      rejected: [],
      noColumnTables: [],
      missingTables: [...new Set(items.flatMap((item) => item.missingTables ?? []))],
      poolAddedTables: [],
      hasTablePoolInfo: false,
    }
  }

  const record = raw !== null && typeof raw === 'object' ? (raw as Record<string, unknown>) : {}
  const itemsRaw = Array.isArray(record.items)
    ? record.items
    : Array.isArray(record.list)
      ? record.list
      : Array.isArray(record.imported)
        ? record.imported
        : []
  const items = itemsRaw as ExampleImportItem[]
  return {
    items,
    rejected: normalizeRejected(record.rejected),
    noColumnTables: normalizeStringList(record.noColumnTables ?? record.no_column_tables),
    missingTables: normalizeStringList(record.missingTables ?? record.missing_tables),
    poolAddedTables: normalizeStringList(record.poolAddedTables ?? record.pool_added_tables),
    hasTablePoolInfo:
      'poolAddedTables' in record ||
      'pool_added_tables' in record ||
      'noColumnTables' in record ||
      'no_column_tables' in record ||
      'rejected' in record,
  }
}

/** AI 生成问题描述（ids 为空 = 处理全部缺描述的范例） */
export function aiDescribeExamples(ids?: number[], dsId?: number): Promise<ExampleAiDescribeResult> {
  const data: Record<string, number[] | number> = {}
  if (ids !== undefined && ids.length > 0) data.ids = ids
  if (dsId !== undefined) data.dsId = dsId
  return request<ExampleAiDescribeResult>({
    url: '/admin/examples/ai-describe',
    method: 'post',
    data,
    timeout: 180_000,
    silent: true,
  })
}

// ---------------------------------------------------------------------------
// 枚举值（docs/04 §5.3）
// ---------------------------------------------------------------------------

export interface EnumQuery {
  tableName?: string
  columnName?: string
  dsId?: number
}

export async function getEnumList(
  query: EnumQuery = {},
): Promise<{ list: EnumItem[]; total: number; dsScoped: boolean }> {
  const baseParams: Record<string, string> = {}
  if (query.tableName !== undefined && query.tableName !== '') baseParams.tableName = query.tableName
  if (query.columnName !== undefined && query.columnName !== '') baseParams.columnName = query.columnName
  if (query.dsId !== undefined) {
    try {
      const result = await request<{ list: EnumItem[]; total: number }>({
        url: '/admin/enums',
        method: 'get',
        params: { ...baseParams, dsId: query.dsId },
        silent: true,
      })
      return { ...result, dsScoped: true }
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[admin/enums] 后端暂不支持 dsId，已降级查询', error)
    }
  }
  const result = await request<{ list: EnumItem[]; total: number }>({
    url: '/admin/enums',
    method: 'get',
    params: baseParams,
    silent: true,
  })
  return { ...result, dsScoped: false }
}

/** 采样枚举最新取值 */
export function sampleEnums(tableName: string, columnName: string): Promise<EnumSampleResult> {
  return request<EnumSampleResult>({
    url: '/admin/enums/sample',
    method: 'post',
    data: { tableName, columnName },
    timeout: 60_000,
    silent: true,
  })
}

/** AI 标注枚举中文含义 */
export function aiLabelEnums(tableName: string, columnName: string): Promise<EnumAiLabelResult> {
  return request<EnumAiLabelResult>({
    url: '/admin/enums/ai-label',
    method: 'post',
    data: { tableName, columnName },
    timeout: 180_000,
    silent: true,
  })
}

/** 修改枚举含义/审核状态（只提交改动字段） */
export function updateEnum(id: number, payload: EnumUpdatePayload): Promise<EnumItem> {
  return request<EnumItem>({ url: `/admin/enums/${id}`, method: 'put', data: payload, silent: true })
}

/** 批量确认/拒绝枚举 */
export function batchReviewEnums(ids: number[], reviewStatus: number): Promise<BatchReviewResult> {
  return request<BatchReviewResult>({
    url: '/admin/enums/batch-review',
    method: 'post',
    data: { ids, reviewStatus, review_status: reviewStatus },
    silent: true,
  })
}

// ---------------------------------------------------------------------------
// 多知识库：表池（M5）
// ---------------------------------------------------------------------------

/** 更新表元数据（中文名 / 表池状态 / 常用标记 / 强制过滤列） */
export function updateDictTable(tableId: number, payload: TableUpdatePayload): Promise<AdminDictTable> {
  return request<AdminDictTable>({
    url: `/admin/dict/tables/${tableId}`,
    method: 'put',
    data: payload,
    silent: true,
  })
}

/** 修改表池状态：1 纳入核心池 / 0 移出 */
export function updateDictTablePool(tableId: number, poolStatus: number): Promise<AdminDictTable> {
  return updateDictTable(tableId, { poolStatus })
}

/** 修改表中文名（businessName，会立即刷新 schema 缓存） */
export function updateDictTableName(tableId: number, businessName: string): Promise<AdminDictTable> {
  return updateDictTable(tableId, { businessName })
}

// ---------------------------------------------------------------------------
// 多知识库：口径作用域（M5）
// ---------------------------------------------------------------------------

export type GlossaryScopeFilter = 'all' | 'global' | 'ds'

/** 口径列表（支持按作用域过滤） */
export function getGlossaryListByScope(
  scope: GlossaryScopeFilter,
  dsId: number,
  keyword = '',
): Promise<PagedList<GlossaryItem>> {
  const params: Record<string, string | number> = { scope, page: 1, size: 500 }
  if (scope === 'ds') params.dsId = dsId
  if (keyword !== '') params.keyword = keyword
  return request<PagedList<GlossaryItem>>({ url: '/admin/glossary', method: 'get', params, silent: true })
}

// ---------------------------------------------------------------------------
// 组织字典（M5）
// ---------------------------------------------------------------------------

export interface OrgQuery {
  dsId?: number
  keyword?: string
  page?: number
  size?: number
}

/** 组织单位列表 */
export function getOrgList(query: OrgQuery = {}): Promise<PagedList<OrgItem>> {
  const { dsId, keyword, page = 1, size = 50 } = query
  const params: Record<string, string | number> = { page, size }
  if (dsId !== undefined) params.dsId = dsId
  if (keyword !== undefined && keyword !== '') params.keyword = keyword
  return request<PagedList<OrgItem>>({ url: '/admin/orgs', method: 'get', params, silent: true })
}

/** 修改组织单位（只提交改动字段） */
export function updateOrg(id: number, payload: OrgUpdatePayload): Promise<OrgItem> {
  return request<OrgItem>({ url: `/admin/orgs/${id}`, method: 'put', data: payload, silent: true })
}

// ---------------------------------------------------------------------------
// 问答日志（M6）：后端 M12 前不支持 dsId，降级后按 SQL 表前缀兜底过滤
// ---------------------------------------------------------------------------

export interface ChatLogQuery {
  dsId?: number
  page?: number
  size?: number
  messageId?: number
  operatorName?: string
  dateFrom?: string
  dateTo?: string
  execStatus?: ExecStatus
  keyword?: string
}

export async function getChatLogs(query: ChatLogQuery = {}): Promise<PagedList<ChatLogItem> & { dsScoped: boolean }> {
  const {
    dsId,
    page = 1,
    size = 50,
    messageId,
    operatorName,
    dateFrom,
    dateTo,
    execStatus,
    keyword,
  } = query
  const baseParams: Record<string, string | number> = { page, size }
  if (messageId !== undefined) baseParams.messageId = messageId
  if (operatorName !== undefined && operatorName !== '') baseParams.operatorName = operatorName
  if (dateFrom !== undefined && dateFrom !== '') baseParams.dateFrom = dateFrom
  if (dateTo !== undefined && dateTo !== '') baseParams.dateTo = dateTo
  if (execStatus !== undefined) baseParams.execStatus = execStatus
  if (keyword !== undefined && keyword !== '') baseParams.keyword = keyword
  if (dsId !== undefined) {
    try {
      const result = await request<PagedList<ChatLogItem>>({
        url: '/admin/logs/chat',
        method: 'get',
        params: { ...baseParams, dsId },
        silent: true,
      })
      return { ...result, dsScoped: true }
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[admin/logs/chat] 后端暂不支持 dsId，已降级并按 SQL 表前缀兜底过滤', error)
    }
  }
  const result = await request<PagedList<ChatLogItem>>({
    url: '/admin/logs/chat',
    method: 'get',
    params: baseParams,
    silent: true,
  })
  return { ...result, dsScoped: false }
}


// ---------------------------------------------------------------------------
// 中央代码表（M6/M12）：epmp 的枚举按 code_type 组织，不在字段上
// ---------------------------------------------------------------------------

export interface CodeQuery {
  dsId?: number
  codeType?: string
  page?: number
  size?: number
}

export interface CodesResult {
  list: CodeItem[]
  total: number
  page: number
  size: number
  codeTypes: CodeTypeCount[]
}

export async function getCodes(query: CodeQuery = {}): Promise<CodesResult> {
  const { dsId, codeType, page = 1, size = 200 } = query
  const params: Record<string, string | number> = { page, size }
  if (dsId !== undefined) params.dsId = dsId
  if (codeType !== undefined && codeType !== '') params.codeType = codeType
  try {
    return await request<CodesResult>({ url: '/admin/codes', method: 'get', params, silent: true })
  } catch (error) {
    // 后端 M12 前没有代码表接口：降级为空，页面显示「接口待上线」而不是白屏
    console.warn('[admin/codes] 中央代码表接口暂不可用', error)
    return { list: [], total: 0, page, size, codeTypes: [] }
  }
}

/**
 * 字段枚举解析（M13）：
 * - codeType + source=CODE_DICT → 值来自中央代码表，list 已带 value/name
 * - codeType + source=COLUMN_ENUM → 值来自字段采样
 * - codeType=null + hint → 普通字段或没有映射
 */
/** 修改中央代码表的一条枚举：中文名 / 审核状态（M15，接口未就绪时页面降级提示） */
export function updateCode(id: number, payload: { codeName?: string; reviewStatus?: number }): Promise<CodeItem> {
  return request<CodeItem>({
    url: `/admin/codes/${id}`,
    method: 'put',
    data: payload,
    silent: true,
  })
}
export async function getFieldCodes(
  dsId: number,
  tableName: string,
  columnName: string,
): Promise<FieldCodesResult> {
  try {
    return await request<FieldCodesResult>({
      url: '/admin/enums/field-codes',
      method: 'get',
      params: { dsId, tableName, columnName },
      silent: true,
    })
  } catch (error) {
    console.warn('[admin/enums/field-codes] 字段枚举解析接口不可用', error)
    return {
      codeType: null,
      source: null,
      list: [],
      total: 0,
      hint: '字段枚举解析接口暂不可用，请稍后重试',
    }
  }
}


// ---------------------------------------------------------------------------
// M19：DDL 导入 / 范例同步表池
// ---------------------------------------------------------------------------

function normalizeStringList(raw: unknown): string[] {
  if (!Array.isArray(raw)) return []
  return raw
    .map((item) => {
      if (typeof item === 'string') return item
      if (item !== null && typeof item === 'object') {
        const record = item as Record<string, unknown>
        for (const key of ['tableName', 'table_name', 'name', 'message', 'msg']) {
          const value = record[key]
          if (typeof value === 'string' && value !== '') return value
        }
      }
      return ''
    })
    .filter((item) => item !== '')
}

function normalizeDdlPreview(raw: unknown): DdlPreviewResult {
  const record = raw !== null && typeof raw === 'object' ? (raw as Record<string, unknown>) : {}
  const tableRaw = record.table !== null && typeof record.table === 'object' ? (record.table as Record<string, unknown>) : {}
  const columnsRaw = Array.isArray(record.columns)
    ? record.columns
    : Array.isArray(record.fields)
      ? record.fields
      : Array.isArray(tableRaw.columns)
        ? tableRaw.columns
        : []
  const columns: DdlColumnPreview[] = columnsRaw.map((item) => {
    const row = item !== null && typeof item === 'object' ? (item as Record<string, unknown>) : {}
    const name = String(row.columnName ?? row.column_name ?? row.name ?? '')
    const dataType = String(row.dataType ?? row.data_type ?? row.type ?? '')
    const nullableRaw = row.nullable ?? row.isNullable ?? row.is_nullable
    return {
      columnName: name,
      dataType,
      nullable: typeof nullableRaw === 'boolean' ? nullableRaw : null,
      comment: row.comment !== undefined && row.comment !== null ? String(row.comment) : row.businessName !== undefined && row.businessName !== null ? String(row.businessName) : null,
    }
  })
  return {
    tableName: String(record.tableName ?? record.table_name ?? tableRaw.tableName ?? tableRaw.table_name ?? tableRaw.name ?? ''),
    tableComment:
      record.tableComment !== undefined && record.tableComment !== null
        ? String(record.tableComment)
        : record.table_comment !== undefined && record.table_comment !== null
          ? String(record.table_comment)
          : tableRaw.comment !== undefined && tableRaw.comment !== null
            ? String(tableRaw.comment)
            : null,
    columns,
    warnings: normalizeStringList(record.warnings),
    tableExists: record.tableExists === true || record.table_exists === true,
    isDict: record.isDict === true || record.is_dict === true,
  }
}

export interface DdlPreviewResponse {
  available: boolean
  data: DdlPreviewResult | null
}

// ---------------------------------------------------------------------------
// 问题审查
// ---------------------------------------------------------------------------

export interface AdminReviewQuery {
  dsId?: number
  status?: SqlReviewStatus | 'ALL'
  issueType?: string
  keyword?: string
  page?: number
  size?: number
  messageId?: number
}

export function getAdminReviews(query: AdminReviewQuery = {}): Promise<SqlReviewListResult> {
  const { dsId, status, issueType, keyword, page = 1, size = 20, messageId } = query
  const params: Record<string, string | number> = { page, size }
  if (dsId !== undefined) params.dsId = dsId
  if (status !== undefined && status !== 'ALL') params.status = status
  if (issueType !== undefined && issueType !== '') params.issueType = issueType
  if (keyword !== undefined && keyword !== '') params.keyword = keyword
  if (messageId !== undefined) params.messageId = messageId
  return request<SqlReviewListResult>({
    url: '/admin/reviews',
    method: 'get',
    params,
    silent: true,
  })
}

export function getAdminReviewSummary(dsId?: number): Promise<SqlReviewSummary> {
  const params: Record<string, number> = {}
  if (dsId !== undefined) params.dsId = dsId
  return request<SqlReviewSummary>({
    url: '/admin/reviews/summary',
    method: 'get',
    params,
    silent: true,
  })
}

export function createAdminReviewFromMessage(
  payload: AdminReviewFromMessagePayload,
): Promise<SqlReviewItem> {
  return request<SqlReviewItem>({
    url: '/admin/reviews/from-message',
    method: 'post',
    data: payload,
    silent: true,
  })
}

export function updateAdminReview(
  id: number,
  payload: AdminReviewUpdatePayload,
): Promise<AdminReviewUpdateResult> {
  return request<AdminReviewUpdateResult>({
    url: `/admin/reviews/${id}`,
    method: 'put',
    data: payload,
    silent: true,
  })
}

export function deleteAdminReview(id: number): Promise<void> {
  return request<void>({
    url: `/admin/reviews/${id}`,
    method: 'delete',
    silent: true,
  })
}

/** DDL 解析预览（M19，供数据源页导入表结构） */
export async function previewDdlImport(dsId: number, ddl: string): Promise<DdlPreviewResponse> {
  try {
    const raw = await request<unknown>({
      url: '/admin/datasources/' + dsId + '/ddl/preview',
      method: 'post',
      data: { ddl },
      timeout: 30_000,
      silent: true,
    })
    return { available: true, data: normalizeDdlPreview(raw) }
  } catch (error) {
    if (isApiNotFound(error) || isUnsupportedParamError(error)) {
      console.info('[admin/ddl/preview] 接口开发中，已降级提示', error)
      return { available: false, data: null }
    }
    throw error
  }
}

export interface DdlImportResponse {
  available: boolean
  data: DdlImportResult | null
}

/** 确认导入 DDL（M19）：建表 + 写字典 + 纳入核心池 */
export async function importDdl(dsId: number, ddl: string): Promise<DdlImportResponse> {
  try {
    const raw = await request<unknown>({
      url: '/admin/datasources/' + dsId + '/ddl/import',
      method: 'post',
      data: { ddl },
      timeout: 60_000,
      silent: true,
    })
    const record = raw !== null && typeof raw === 'object' ? (raw as Record<string, unknown>) : {}
    const columnCountRaw = record.columnCount ?? record.column_count ?? record.fieldCount
    const columns = Array.isArray(record.columns) ? record.columns.length : 0
    return {
      available: true,
      data: {
        tableName: String(record.tableName ?? record.table_name ?? ''),
        columnCount:
          typeof columnCountRaw === 'number' ? columnCountRaw : columns,
        poolStatus: typeof record.poolStatus === 'number' ? record.poolStatus : undefined,
        warnings: normalizeStringList(record.warnings),
      },
    }
  } catch (error) {
    if (isApiNotFound(error) || isUnsupportedParamError(error)) {
      console.info('[admin/ddl/import] 接口开发中，已降级提示', error)
      return { available: false, data: null }
    }
    throw error
  }
}

export interface SyncTablePoolResponse {
  available: boolean
  data: SyncTablePoolResult | null
}

/** 范例库同步表池（M19）：apply=false 先 dry-run，确认后 apply=true */
export async function syncExampleTablePool(dsId: number, apply: boolean): Promise<SyncTablePoolResponse> {
  try {
    const raw = await request<unknown>({
      url: '/admin/examples/sync-table-pool',
      method: 'post',
      data: { dsId, apply },
      timeout: 60_000,
      silent: true,
    })
    const record = raw !== null && typeof raw === 'object' ? (raw as Record<string, unknown>) : {}
    const numOf = (keys: string[]): number => {
      for (const key of keys) {
        const value = record[key]
        if (typeof value === 'number' && Number.isFinite(value)) return value
        if (typeof value === 'string' && value !== '' && !Number.isNaN(Number(value))) return Number(value)
      }
      return 0
    }
    const before = record.before !== null && typeof record.before === 'object' ? (record.before as Record<string, unknown>) : {}
    const explicitAdd = normalizeStringList(record.addTables ?? record.add ?? record.toAdd ?? record.added)
    const poolIn = normalizeStringList(record.poolIn ?? record.pool_in)
    const poolOut = normalizeStringList(record.poolOut ?? record.pool_out)
    const explicitRemove = normalizeStringList(record.removeTables ?? record.remove ?? record.toRemove ?? record.removed)
    const removeTables = explicitRemove.length > 0 ? explicitRemove : poolOut
    const currentPoolCount = numOf(['currentPoolCount', 'current_pool_count', 'poolBefore', 'beforeCount']) || numOf(['pool']) || (typeof before.pool === 'number' ? before.pool : 0)
    const afterPoolCount =
      numOf(['afterPoolCount', 'after_pool_count', 'poolAfter', 'afterCount']) || poolIn.length || 0
    const addCount = explicitAdd.length > 0 ? explicitAdd.length : Math.max(0, afterPoolCount - currentPoolCount + removeTables.length)
    return {
      available: true,
      data: {
        addTables: explicitAdd,
        addCount,
        removeTables,
        missingTables: normalizeStringList(record.missingTables ?? record.missing ?? record.notFound),
        currentPoolCount,
        afterPoolCount,
        exampleCount: numOf(['exampleCount', 'example_count']) || undefined,
      },
    }
  } catch (error) {
    if (isApiNotFound(error) || isUnsupportedParamError(error)) {
      console.info('[admin/examples/sync-table-pool] 接口开发中，已降级提示', error)
      return { available: false, data: null }
    }
    throw error
  }
}
