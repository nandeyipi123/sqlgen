/**
 * 业务系统 / 知识库过滤兜底工具 + schema 表名拆分工具
 *
 * 后端 `/api/dict/*`、`/admin/examples`、`/admin/logs/chat` 等接口在 M12 上线前
 * 不支持 dsId；前端按表名 / SQL 表引用做兜底过滤：
 *   - 示例库 ds=1：无 schema 前缀的 c_*（排除 cmo_*）
 *   - 营销系统 ds=2：支持多 schema（wj_pro_epmp / wj_pro_hbase / wj_pro_ntwx 等）及 m_* / ac_* / cmo_*
 * 后端支持 dsId 后，服务端会先过滤；这里兼容多 schema 写法，避免误伤。
 */

export interface ParsedTableRef {
  schemaName: string
  rawTableName: string
}

/**
 * 统一解析表的「所属库」与「原始表名」：
 * 优先使用后端返回的 schemaName / rawTableName，缺失时按 tableName 中的 "." 拆分。
 */
export function parseTableRef(table: {
  tableName: string
  schemaName?: string | null
  rawTableName?: string | null
}): ParsedTableRef {
  const explicitSchema = typeof table.schemaName === 'string' ? table.schemaName.trim() : ''
  const explicitRaw = typeof table.rawTableName === 'string' ? table.rawTableName.trim() : ''
  if (explicitSchema !== '' && explicitRaw !== '') {
    return { schemaName: explicitSchema, rawTableName: explicitRaw }
  }
  const full = table.tableName.trim()
  const dotIdx = full.indexOf('.')
  if (dotIdx > 0) {
    return {
      schemaName: explicitSchema !== '' ? explicitSchema : full.slice(0, dotIdx),
      rawTableName: explicitRaw !== '' ? explicitRaw : full.slice(dotIdx + 1),
    }
  }
  return {
    schemaName: explicitSchema,
    rawTableName: explicitRaw !== '' ? explicitRaw : full,
  }
}

export function tableBelongsToKb(tableName: string, kbId: number): boolean {
  const { schemaName, rawTableName } = parseTableRef({ tableName })
  if (kbId === 1) {
    return schemaName === '' && /^c_/i.test(rawTableName) && !/^cmo_/i.test(rawTableName)
  }
  if (kbId === 2) {
    // 多 schema 表（如 wj_pro_hbase.collection_load_curve_96_wide_spark）或营销前缀表均归属本系统
    if (schemaName !== '') return true
    if (/^(m_|ac_|cmo_)/i.test(rawTableName)) return true
    // 仅排除示例库专属的无 schema 前缀 c_* 表
    return !/^c_/i.test(rawTableName)
  }
  return true
}

/** 提取 SQL 中 FROM / JOIN 后的表引用（忽略子查询括号） */
function extractSqlTableRefs(sql: string): string[] {
  const refs: string[] = []
  const regex = /\b(?:from|join)\s+`?([a-z][a-z0-9_]*(?:\s*\.\s*`?[a-z][a-z0-9_]*)?)`?/gi
  let match: RegExpExecArray | null = regex.exec(sql)
  while (match !== null) {
    const raw = (match[1] ?? '').replace(/`/g, '').replace(/\s+/g, '')
    if (raw !== '') refs.push(raw)
    match = regex.exec(sql)
  }
  return refs
}

/** SQL 文本里出现的表是否属于指定业务系统（用于日志/范例的兜底过滤） */
export function sqlBelongsToKb(sql: string, kbId: number): boolean {
  const text = sql.trim()
  if (text === '') return true
  const tableRefs = extractSqlTableRefs(text)
  if (tableRefs.length > 0) {
    if (kbId === 1) {
      return tableRefs.every((ref) => tableBelongsToKb(ref, 1))
    }
    if (kbId === 2) {
      return tableRefs.some((ref) => tableBelongsToKb(ref, 2))
    }
    return true
  }
  if (kbId === 1) {
    if (/\b(?:wj_pro_[a-z0-9_]+|epmp|hbase|ntwx)\.[a-z0-9_]+/i.test(text)) return false
    if (/\b(m_|ac_|cmo_)[a-z0-9_]+/i.test(text)) return false
    return /\bc_[a-z0-9_]+/i.test(text)
  }
  if (kbId === 2) {
    if (/\b(?:wj_pro_[a-z0-9_]+|epmp|hbase|ntwx)\.[a-z0-9_]+/i.test(text)) return true
    if (/\b(m_|ac_|cmo_)[a-z0-9_]+/i.test(text)) return true
    return !/\bc_[a-z0-9_]+/i.test(text)
  }
  return true
}

/** 带业务系统名的空态文案 */
export function kbEmptyText(kbName: string, subject = '数据'): string {
  return `当前业务系统（${kbName}）没有匹配的${subject}`
}
