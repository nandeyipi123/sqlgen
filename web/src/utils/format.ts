/** 展示格式化工具（只做展示层转换，不改业务数据） */

/**
 * 数据预览行数：契约 §3.3 rowCount = min(实际, 2000)，超过 2000 用 rowCountCapped 标记。
 * 绝不能靠 rowCount === 2000 判断截断（正好 2000 行会被误判）。
 */
export function formatRowCount(rowCount: number | null | undefined, capped = false): string {
  if (rowCount === null || rowCount === undefined) return '—'
  if (capped) return '2000+'
  return rowCount.toLocaleString('zh-CN')
}

/** 行数完整文案：2000+ 行（已截断） / 1,247 行 / — */
export function formatRowCountLabel(rowCount: number | null | undefined, capped = false): string {
  if (rowCount === null || rowCount === undefined) return '—'
  return capped ? '2000+ 行（已截断）' : `${rowCount.toLocaleString('zh-CN')} 行`
}

/** 耗时：小于 1 秒显示毫秒，否则显示秒（保留 1 位小数） */
export function formatElapsed(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || ms < 0) return '—'
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(1)} s`
}

/** 置信度百分比：0.86 → 86% */
export function formatConfidence(confidence: number | null | undefined): string {
  if (confidence === null || confidence === undefined) return '—'
  return `${Math.round(confidence * 100)}%`
}

/** 时间戳（本地时区）→ yyyyMMddHHmm */
function formatTimestampMinute(date: Date): string {
  const pad = (value: number): string => String(value).padStart(2, '0')
  return `${date.getFullYear()}${pad(date.getMonth() + 1)}${pad(date.getDate())}${pad(date.getHours())}${pad(date.getMinutes())}`
}

/**
 * 下载文件名：问题前 20 字 + yyyyMMddHHmm + .sql
 * 去掉 Windows 文件名非法字符，避免下载失败。
 */
export function buildSqlFileName(question: string | undefined, date: Date = new Date()): string {
  const raw = (question ?? '').trim() || 'SQL查询'
  const prefix = raw.slice(0, 20).replace(/[\\/:*?"<>|\r\n\t]+/g, '_').replace(/\s+/g, '_')
  return `${prefix}_${formatTimestampMinute(date)}.sql`
}

/**
 * 解析后端时间字符串（契约：yyyy-MM-dd HH:mm:ss，不做时区转换）
 * 解析失败返回 null，调用方按「未知」处理。
 */
export function parseBackendDateTime(value: string | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null
  const matched = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})/.exec(value)
  if (matched !== null) {
    const [, year, month, day, hour, minute, second] = matched
    return new Date(
      Number(year),
      Number(month) - 1,
      Number(day),
      Number(hour),
      Number(minute),
      Number(second),
    ).getTime()
  }
  const fallback = Date.parse(value)
  return Number.isNaN(fallback) ? null : fallback
}

/** 相对时间：刚刚 / N 分钟前 / N 小时前 / N 天前 / yyyy-MM-dd */
export function formatRelativeTime(value: string | null | undefined, now = Date.now()): string {
  if (value === null || value === undefined || value === '') return '—'
  const timestamp = parseBackendDateTime(value)
  if (timestamp === null) return value
  const diffMs = now - timestamp
  if (diffMs < 0) return '刚刚'
  const minutes = Math.floor(diffMs / 60_000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days} 天前`
  const date = new Date(timestamp)
  const pad = (n: number): string => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

/**
 * 剩余时间（管理员 token 倒计时）
 * - 超过 1 小时：`9 小时 58 分`（管理员有效期 10 小时，显示成 `599:59` 会看不懂）
 * - 1 小时以内：`mm:ss`
 */
export function formatRemainingTime(remainingMs: number): string {
  const safe = Math.max(0, remainingMs)
  const totalSeconds = Math.floor(safe / 1000)
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const seconds = totalSeconds % 60
  if (hours > 0) {
    return minutes > 0 ? `${hours} 小时 ${minutes} 分` : `${hours} 小时`
  }
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}
