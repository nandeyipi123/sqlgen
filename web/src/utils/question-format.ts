/**
 * 标准提问格式（M15）
 *
 * 产品要求：提问必须包含「组织编号」和「需要的列」两项，否则不发送；
 * 本文件只放纯函数，便于以后单测/复用。
 */

/** 提问模板示例（对话页展示/复制用，用户改组织编号和列后发送） */
export const STANDARD_QUESTION_TEMPLATE =
  '请查询组织编号为 5100120 下所有用户的欠费清单，包括列：供电单位、用户编号、用户名称、欠费年月、欠费值。时间范围：2025年1月-2025年6月。'

/** 组织编号正则：组织编号为 5100120 或 5100120、5100150 */
export const ORG_NO_PATTERN = /组织编号[为是:：]?\s*[0-9]{4,12}([、,，和/]\s*[0-9]{4,12})*/

/** 列清单引导词：包括列：A、B / 需要的列：A、B */
const COLUMN_LEAD_PATTERN = /(包括列|包含列|需要的?列|输出列|显示列)[为是]?[：:]/

/** 列名分隔符 */
const COLUMN_SEPARATOR_PATTERN = /[、,，/；;]/

export interface StandardQuestionDraft {
  /** 组织编号，支持逗号/顿号/斜杠分隔多个 */
  orgNos: string
  /** 需要的列（显示名） */
  columns: string[]
  /** 查询内容（可选，默认“数据”） */
  topic?: string
  /** 时间范围（可选） */
  timeRange?: string
  /** 其他条件（可选） */
  otherConditions?: string
}

export type StandardQuestionMissing = 'orgNo' | 'columns'

export interface StandardQuestionValidation {
  valid: boolean
  missing: StandardQuestionMissing[]
  /** 缺哪一项的可读提示 */
  errors: string[]
}

const MISSING_MESSAGE: Record<StandardQuestionMissing, string> = {
  orgNo: '缺少组织编号：请写明「组织编号为 5100120」（可多个，用、分隔）',
  columns: '缺少列清单：请写明「包括列：列1、列2」（至少 2 列）',
}

/** 从问题文本中解析组织编号列表 */
export function extractOrgNos(text: string): string[] {
  const match = ORG_NO_PATTERN.exec(text)
  if (match === null) return []
  const tail = match[0].replace(/^组织编号[为是:：]?\s*/, '')
  return tail
    .split(/[、,，和/]/)
    .map((item) => item.trim())
    .filter((item) => /^[0-9]{4,12}$/.test(item))
}

/** 从问题文本中解析列清单（冒号后到句号/换行前，至少 2 个非空列名） */
export function extractColumns(text: string): string[] {
  const lead = COLUMN_LEAD_PATTERN.exec(text)
  if (lead === null) return []
  const start = lead.index + lead[0].length
  const tail = text.slice(start)
  const endMatch = tail.search(/[。\n\r]/)
  const segment = endMatch >= 0 ? tail.slice(0, endMatch) : tail
  return segment
    .split(COLUMN_SEPARATOR_PATTERN)
    .map((item) => item.trim())
    .filter((item) => item !== '')
}

/**
 * 发送前硬校验：必须含组织编号 + 至少 2 列的列清单。
 * 返回缺项与对应提示，UI 据此在输入框下方显示红字。
 */
export function validateStandardQuestion(question: string): StandardQuestionValidation {
  const text = question.trim()
  const missing: StandardQuestionMissing[] = []
  if (extractOrgNos(text).length === 0) missing.push('orgNo')
  if (extractColumns(text).length < 2) missing.push('columns')
  return {
    valid: missing.length === 0,
    missing,
    errors: missing.map((item) => MISSING_MESSAGE[item]),
  }
}

/** 标准化组织编号：去空格、统一用「、」连接 */
export function normalizeOrgNos(input: string): string {
  return input
    .split(/[、,，和/／\s]+/)
    .map((item) => item.trim())
    .filter((item) => /^[0-9]{4,12}$/.test(item))
    .join('、')
}

/** 按固定模板生成标准问题（列名按用户选择顺序） */
export function buildStandardQuestion(draft: StandardQuestionDraft): string {
  const orgNos = normalizeOrgNos(draft.orgNos)
  const columns = draft.columns.map((item) => item.trim()).filter((item) => item !== '')
  const topic = (draft.topic ?? '').trim() !== '' ? (draft.topic ?? '').trim() : '数据'
  const parts: string[] = [`请查询组织编号为 ${orgNos} 下所有用户的${topic}，包括列：${columns.join('、')}。`]
  const timeRange = (draft.timeRange ?? '').trim()
  if (timeRange !== '') parts.push(`时间范围：${timeRange}。`)
  const other = (draft.otherConditions ?? '').trim()
  if (other !== '') parts.push(`其他条件：${other}。`)
  return parts.join('')
}
