/**
 * 知识库过滤兜底工具
 *
 * 后端 `/api/dict/*`、`/admin/examples`、`/admin/logs/chat` 等接口在 M12 上线前
 * 还不支持 dsId；前端先按表名 / SQL 里的表前缀做兜底过滤：
 *   - 示例库 ds=1：表名 c_*
 *   - 营销库 ds=2：表名 m_* / ac_* / cmo_*
 * 后端支持 dsId 后，服务端会先过滤，这里再过滤也不会误伤。
 */

export function tableBelongsToKb(tableName: string, kbId: number): boolean {
  if (kbId === 2) return /^(m_|ac_|cmo_)/i.test(tableName)
  if (kbId === 1) return /^c_/i.test(tableName)
  return true
}

/** SQL 文本里出现的表是否属于指定知识库（用于日志/范例的兜底过滤） */
export function sqlBelongsToKb(sql: string, kbId: number): boolean {
  if (kbId === 2) return /\b(m_|ac_|cmo_)[a-z0-9_]+/i.test(sql)
  if (kbId === 1) return /\bc_[a-z0-9_]+/i.test(sql)
  return true
}

/** 带知识库名的空态文案 */
export function kbEmptyText(kbName: string, subject = '数据'): string {
  return `当前知识库（${kbName}）没有匹配的${subject}`
}
