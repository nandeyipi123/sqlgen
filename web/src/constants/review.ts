/**
 * 问题审查相关选项（与后端校验常量逐字一致）
 */

/** 问题类型（与后端 VALID_ISSUE_TYPES 一致） */
export const ISSUE_TYPE_OPTIONS: string[] = [
  '表选错/缺表',
  '字段不对/缺字段',
  '缺枚举值',
  '业务口径不对',
  '关联条件错',
  'SQL报错',
  '其他',
]

/** 处理归因（与后端 VALID_RESOLUTION_TYPES 一致） */
export const RESOLUTION_TYPE_OPTIONS: string[] = [
  '补表/字段',
  '补枚举',
  '补口径',
  '加范例',
  '调Prompt/规则',
  '其他',
]

/** 范例业务域（与后端 VALID_DOMAINS 一致） */
export const EXAMPLE_DOMAIN_OPTIONS: string[] = [
  '客户档案',
  '电费',
  '电量',
  '电费电量',
  '计量',
  '台区',
  '采集',
  '费控',
  '缴费',
  '其他',
]
