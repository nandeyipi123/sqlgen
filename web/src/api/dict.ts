/** 字段速查接口（docs/04 §4，前台只读） */

import { isApiNotFound, isUnsupportedParamError, request } from './http'
import type {
  DictColumnSearchItem,
  DictEnumFieldResult,
  DictEnumSearchItem,
  DictEnumTypeItem,
  DictEnumUsageField,
  DictEnumValue,
  DictOrgItem,
  DictOrgNode,
  DictTable,
  DictTableColumns,
} from './types'

/** 带 dsScoped 标记的结果：false 表示后端不支持 dsId，页面需按表名前缀兜底过滤 */
export interface DictTablesResult {
  list: DictTable[]
  dsScoped: boolean
}

export interface DictColumnsResult {
  list: DictColumnSearchItem[]
  dsScoped: boolean
}

/**
 * 查询当前业务系统下所有非空 schema（默认库排最前）
 * 旧后端无此接口时降级返回空数组，不影响单库体验。
 */
export async function getPublicSchemas(dsId?: number): Promise<string[]> {
  try {
    const params: Record<string, number> = {}
    if (dsId !== undefined) params.dsId = dsId
    const raw = await request<unknown>({
      url: '/dict/schemas',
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

/**
 * 搜表（表名 / 中文名）
 * 传 dsId 时若后端返回 400「不支持的查询参数」→ 降级重试不带 dsId，由页面按前缀兜底。
 */
export async function getDictTables(
  keyword = '',
  commonOnly = false,
  dsId?: number,
  schemaName?: string,
): Promise<DictTablesResult> {
  const normalizedSchema = schemaName?.trim() ?? ''
  if (dsId !== undefined) {
    try {
      const params: Record<string, string | number | boolean> = { keyword, commonOnly, dsId }
      if (normalizedSchema !== '') params.schemaName = normalizedSchema
      const result = await request<{ list: DictTable[] }>({
        url: '/dict/tables',
        method: 'get',
        params,
        silent: true,
      })
      return { list: result.list, dsScoped: true }
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[dict] 后端暂不支持 dsId/schemaName，已降级为按表名前缀过滤业务系统', error)
    }
  }
  const params: Record<string, string | boolean> = { keyword, commonOnly }
  if (normalizedSchema !== '') params.schemaName = normalizedSchema
  const result = await request<{ list: DictTable[] }>({
    url: '/dict/tables',
    method: 'get',
    params,
    silent: true,
  })
  return { list: result.list, dsScoped: false }
}

/** 别名导出，与契约命名保持一致 */
export const getPublicTables = getDictTables

/**
 * 某张表的全部字段
 * 必须带 dsId：M11 起后端不传时按默认知识库（ds=1）解析，否则营销库表会 400「表不存在」。
 * 后端不支持 dsId 时降级重试一次，保持旧接口兼容。
 */
export async function getDictTableColumns(
  tableName: string,
  dsId?: number,
  keyword = '',
): Promise<DictTableColumns> {
  if (dsId !== undefined) {
    try {
      return await request<DictTableColumns>({
        url: `/dict/tables/${encodeURIComponent(tableName)}/columns`,
        method: 'get',
        params: { keyword, dsId },
        silent: true,
      })
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[dict] 后端暂不支持 dsId，已降级为按表名查询字段', error)
    }
  }
  return request<DictTableColumns>({
    url: `/dict/tables/${encodeURIComponent(tableName)}/columns`,
    method: 'get',
    params: { keyword },
    silent: true,
  })
}

/** 跨表搜字段（字段名 / 中文名） */
export async function searchDictColumns(
  keyword: string,
  limit = 50,
  dsId?: number,
  schemaName?: string,
): Promise<DictColumnsResult> {
  const normalizedSchema = schemaName?.trim() ?? ''
  if (dsId !== undefined) {
    try {
      const params: Record<string, string | number> = { keyword, limit, dsId }
      if (normalizedSchema !== '') params.schemaName = normalizedSchema
      const result = await request<{ list: DictColumnSearchItem[] }>({
        url: '/dict/columns',
        method: 'get',
        params,
        silent: true,
      })
      return { list: result.list, dsScoped: true }
    } catch (error) {
      if (!isUnsupportedParamError(error)) throw error
      console.warn('[dict] 后端暂不支持 dsId/schemaName，已降级为按表名前缀过滤业务系统', error)
    }
  }
  const params: Record<string, string | number> = { keyword, limit }
  if (normalizedSchema !== '') params.schemaName = normalizedSchema
  const result = await request<{ list: DictColumnSearchItem[] }>({
    url: '/dict/columns',
    method: 'get',
    params,
    silent: true,
  })
  return { list: result.list, dsScoped: false }
}

/** 别名导出，与契约命名保持一致 */
export const searchPublicColumns = searchDictColumns

// ---------------------------------------------------------------------------
// M15：前台枚举速查 / 组织速查
// 接口名与字段已冻结；后端未上线时返回 available=false，页面显示「接口开发中」。
// ---------------------------------------------------------------------------

export interface DictEnumFieldResponse {
  available: boolean
  data: DictEnumFieldResult
}

export interface DictEnumSearchResponse {
  available: boolean
  list: DictEnumSearchItem[]
}

export interface DictEnumTypesResponse {
  available: boolean
  list: DictEnumTypeItem[]
}

export interface DictOrgListResponse {
  available: boolean
  list: DictOrgItem[]
  total: number
  page: number
  size: number
}

function asRecord(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === 'object' ? (value as Record<string, unknown>) : {}
}

function pickString(record: Record<string, unknown>, keys: string[]): string {
  for (const key of keys) {
    const value = record[key]
    if (typeof value === 'string' && value !== '') return value
    if (typeof value === 'number') return String(value)
  }
  return ''
}

function pickNumber(record: Record<string, unknown>, keys: string[]): number {
  for (const key of keys) {
    const value = record[key]
    if (typeof value === 'number' && Number.isFinite(value)) return value
    if (typeof value === 'string' && value !== '' && !Number.isNaN(Number(value))) return Number(value)
  }
  return 0
}

function normalizeEnumValues(raw: unknown): DictEnumValue[] {
  if (!Array.isArray(raw)) return []
  return raw
    .map((item) => {
      const record = asRecord(item)
      return {
        value: pickString(record, ['value', 'codeValue', 'enumValue', 'code']),
        name: pickString(record, ['name', 'codeName', 'enumLabel', 'label']),
      }
    })
    .filter((item) => item.value !== '' || item.name !== '')
}

function normalizeUsageFields(raw: unknown): DictEnumUsageField[] {
  if (!Array.isArray(raw)) return []
  const fields: DictEnumUsageField[] = []
  for (const item of raw) {
    if (typeof item === 'string') {
      const [tableName = '', columnName = ''] = item.split('.')
      if (tableName !== '') fields.push({ tableName, columnName })
      continue
    }
    const record = asRecord(item)
    const tableName = pickString(record, ['tableName', 'table_name', 'table'])
    const columnName = pickString(record, ['columnName', 'column_name', 'column'])
    if (tableName !== '') {
      fields.push({ tableName, columnName, displayName: pickString(record, ['displayName', 'columnDisplayName', 'column_comment']) })
    }
  }
  return fields
}

function isUnavailable(error: unknown): boolean {
  return isApiNotFound(error) || isUnsupportedParamError(error)
}

/** 字段枚举值：/dict/enums/field?dsId&tableName&columnName */
export async function getDictEnumField(dsId: number, tableName: string, columnName: string): Promise<DictEnumFieldResponse> {
  try {
    const raw = await request<unknown>({
      url: '/dict/enums/field',
      method: 'get',
      params: { dsId, tableName, columnName },
      silent: true,
    })
    const record = asRecord(raw)
    return {
      available: true,
      data: {
        dsId,
        tableName: pickString(record, ['tableName', 'table_name']) || tableName,
        columnName: pickString(record, ['columnName', 'column_name']) || columnName,
        displayName: pickString(record, ['displayName', 'columnDisplayName', 'column_comment', 'businessName']),
        codeType: pickString(record, ['codeType', 'code_type']) || null,
        resolvedBy: pickString(record, ['resolvedBy', 'resolved_by', 'source']) || null,
        list: normalizeEnumValues(record.values ?? record.list),
        hint: pickString(record, ['hint', 'hintText']),
      },
    }
  } catch (error) {
    if (!isUnavailable(error)) throw error
    console.info('[dict/enums/field] 接口开发中，已降级', error)
    return {
      available: false,
      data: { tableName, columnName, codeType: null, resolvedBy: null, list: [], hint: '接口开发中' },
    }
  }
}

/** 按值/代码反查：/dict/enums/search?dsId&keyword&limit */
export async function getDictEnumSearch(keyword: string, dsId: number, limit = 50): Promise<DictEnumSearchResponse> {
  try {
    const raw = await request<unknown>({
      url: '/dict/enums/search',
      method: 'get',
      params: { dsId, keyword, limit },
      silent: true,
    })
    const record = asRecord(raw)
    const rawList = Array.isArray(raw) ? raw : Array.isArray(record.list) ? record.list : []
    const list: DictEnumSearchItem[] = rawList.map((item) => {
      const row = asRecord(item)
      return {
        codeType: pickString(row, ['codeType', 'code_type']),
        value: pickString(row, ['value', 'codeValue', 'enumValue', 'code']),
        name: pickString(row, ['name', 'codeName', 'enumLabel', 'label']),
        fields: normalizeUsageFields(row.fields ?? row.usages ?? row.usedFields),
      }
    })
    return { available: true, list }
  } catch (error) {
    if (!isUnavailable(error)) throw error
    console.info('[dict/enums/search] 接口开发中，已降级', error)
    return { available: false, list: [] }
  }
}

/** 代码类型汇总：/dict/enums/types?dsId */
export async function getDictEnumTypes(dsId: number): Promise<DictEnumTypesResponse> {
  try {
    const raw = await request<unknown>({
      url: '/dict/enums/types',
      method: 'get',
      params: { dsId },
      silent: true,
    })
    const record = asRecord(raw)
    const rawList = Array.isArray(raw) ? raw : Array.isArray(record.list) ? record.list : []
    const list: DictEnumTypeItem[] = rawList.map((item) => {
      const row = asRecord(item)
      return {
        codeType: pickString(row, ['codeType', 'code_type']),
        valueCount: pickNumber(row, ['valueCount', 'value_count', 'count']),
        fieldCount: pickNumber(row, ['fieldCount', 'field_count']),
      }
    })
    return { available: true, list }
  } catch (error) {
    if (!isUnavailable(error)) throw error
    console.info('[dict/enums/types] 接口开发中，已降级', error)
    return { available: false, list: [] }
  }
}

/** 组织速查：/dict/orgs?dsId&keyword&page&size */
export async function getDictOrgs(
  dsId: number,
  keyword: string,
  page = 1,
  size = 20,
): Promise<DictOrgListResponse> {
  try {
    const raw = await request<unknown>({
      url: '/dict/orgs',
      method: 'get',
      params: { dsId, keyword, page, size },
      silent: true,
    })
    const record = asRecord(raw)
    const rawList = Array.isArray(raw) ? raw : Array.isArray(record.list) ? record.list : []
    const list: DictOrgItem[] = rawList.map((item) => {
      const row = asRecord(item)
      return {
        orgNo: pickString(row, ['orgNo', 'org_no', 'orgCode', 'code']),
        orgName: pickString(row, ['orgName', 'org_name', 'name']),
        shortName: pickString(row, ['shortName', 'short_name']) || null,
        level: row.level !== undefined && row.level !== null ? Number(row.level) : null,
        parentNo: pickString(row, ['parentNo', 'parent_no', 'parentCode']) || null,
        namePath: pickString(row, ['namePath', 'name_path', 'idPath', 'id_path']) || null,
      }
    })
    return {
      available: true,
      list,
      total: pickNumber(record, ['total']),
      page: pickNumber(record, ['page']) || page,
      size: pickNumber(record, ['size']) || size,
    }
  } catch (error) {
    if (!isUnavailable(error)) throw error
    console.info('[dict/orgs] 接口开发中，已降级', error)
    return { available: false, list: [], total: 0, page, size }
  }
}

// ---------------------------------------------------------------------------
// 组织树（M16）：一次拉全树；接口未上线时返回 available=false，页面走兼容模式
// ---------------------------------------------------------------------------

function normalizeOrgNode(raw: unknown): DictOrgNode {
  const record = asRecord(raw)
  const rawChildren = record.children ?? record.list
  const children = Array.isArray(rawChildren) ? rawChildren.map((item) => normalizeOrgNode(item)) : []
  return {
    orgNo: pickString(record, ['orgNo', 'org_no', 'orgCode', 'code']),
    orgName: pickString(record, ['orgName', 'org_name', 'name']),
    shortName: pickString(record, ['shortName', 'short_name']) || null,
    level: record.level !== undefined && record.level !== null ? Number(record.level) : null,
    parentNo: pickString(record, ['parentNo', 'parent_no', 'parentCode']) || null,
    namePath: pickString(record, ['namePath', 'name_path', 'idPath', 'id_path']) || null,
    matched: record.matched === true,
    childrenCount: pickNumber(record, ['childrenCount', 'children_count']) || children.length,
    children,
  }
}

export interface DictOrgTreeResponse {
  available: boolean
  dsId: number
  total: number
  matched: number
  truncated: boolean
  roots: DictOrgNode[]
}

/** 组织树：/dict/orgs/tree?dsId=（M16） */
export async function getDictOrgsTree(dsId: number): Promise<DictOrgTreeResponse> {
  try {
    const raw = await request<unknown>({
      url: '/dict/orgs/tree',
      method: 'get',
      params: { dsId },
      silent: true,
    })
    const record = asRecord(raw)
    const rawRoots = Array.isArray(raw) ? raw : Array.isArray(record.roots) ? record.roots : []
    return {
      available: true,
      dsId,
      total: pickNumber(record, ['total']),
      matched: pickNumber(record, ['matched']),
      truncated: record.truncated === true,
      roots: rawRoots.map((item) => normalizeOrgNode(item)),
    }
  } catch (error) {
    if (!isUnavailable(error)) throw error
    console.info('[dict/orgs/tree] 接口开发中，页面将使用兼容模式', error)
    return { available: false, dsId, total: 0, matched: 0, truncated: false, roots: [] }
  }
}
