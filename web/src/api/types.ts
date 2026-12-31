/**
 * 接口数据类型 —— 逐字对齐 docs/04-接口契约.md
 *
 * 只放契约里已经写明的字段，不擅自造字段。M2/M3 用到时在此扩展。
 */

/** 非 SSE 接口的统一响应体 */
export interface ApiEnvelope<T> {
  code: number
  msg: string
  data: T
}

/** 试跑档位：自动 / 手动 / 关闭 */
export type ExecVerifyMode = 'AUTO' | 'MANUAL' | 'SCHEMA' | 'OFF'

/** 消息的执行状态（docs/04 §3.1） */
export type ExecStatus = 'OK' | 'ERROR' | 'SKIPPED' | 'UNVERIFIED' | 'SCHEMA_OK'

/** POST /api/auth/login 返回 */
export interface LoginResult {
  token: string
  operatorName: string
  role: string
  expireAt: string
}

/** POST /api/auth/admin-login 返回 */
export interface AdminLoginResult {
  adminToken: string
  expireAt: string
}

/** GET /api/health 返回 */
export interface HealthResult {
  status: string
  version: string
  /** 环境变量是否配置了 DeepSeek API Key */
  llmConfigured: boolean
  execVerifyMode: ExecVerifyMode
}

/** 问答流水线阶段（docs/02 §3） */
export type ChatStage = 'RECALL' | 'GENERATING' | 'VALIDATING' | 'VERIFYING' | 'DONE' | 'ERROR'

/** SSE event: stage 的 data */
export interface ChatStagePayload {
  stage: ChatStage
  msg: string
  /** 仅第一个事件可能带上新会话 id */
  sessionId?: number | null
  messageId?: number | null
}

/** SSE event: result 的 data */
export interface ChatResultPayload {
  sessionId: number
  message: ChatMessage
}

/** 表格单元格值：契约中 rows 为二维数组，元素为字符串 / 数字 / null */
export type TableCell = string | number | null

/** 问题审查状态（与字段字典的 ReviewStatus 区分） */
export type SqlReviewStatus = 'PENDING' | 'RESOLVED' | 'IGNORED'

/** 问答消息（docs/04 §3.1 / §3.3） */
export interface ChatMessage {
  id: number
  /** 该消息所属知识库 id（多知识库） */
  knowledgeBaseId?: number | null
  question: string
  sql: string
  /** 后端格式化展示用 SQL（语义等同原文，可能缺失；不是数据库原文） */
  sqlPretty?: string
  /** O9 语义守卫/缺列/NULL 占位等告警（中文；旧后端/旧消息可能缺失） */
  warnings?: string[]
  /** O9 SQL 中以 NULL AS 占位的列名（旧后端/旧消息可能缺失） */
  nullColumns?: string[]
  explain: string
  assumptions: string[]
  tables: string[]
  confidence: number
  execStatus: ExecStatus
  execError: string | null
  /** 后端统计的行数：min(实际行数, 2000) */
  rowCount: number | null
  /** 行数是否被截断（实际 > 2000 时为 true，前端显示 2000+） */
  rowCountCapped: boolean
  columns: string[]
  /** 二维数组：每行是一个与 columns 对应的数组，最多 10 行（仅预览） */
  rows: TableCell[][]
  repairRounds: number
  elapsedMs: number
  createdAt: string
  /** 问题审查状态（未标记 / 已忽略时为空） */
  reviewStatus?: SqlReviewStatus | null
  /** 用户指出的错处 */
  reviewNote?: string | null
  /** 用户选择的问题类型 */
  reviewIssueTypes?: string[]
}

/** POST /api/chat/messages/{id}/verify 返回（MANUAL 档位手动试跑） */
export interface VerifyResult {
  execStatus: ExecStatus
  rowCount: number | null
  /** 契约 §3.3 新增；旧后端可能不返回，按 false 处理 */
  rowCountCapped?: boolean
  columns: string[]
  rows: TableCell[][]
  execError: string | null
}

/** SSE event: error 的 data */
export interface ChatErrorPayload {
  msg: string
  messageId?: number | null
  retryable?: boolean
  /** 业务错误码：429 = 当日 token 预算已用完（前端不显示重试） */
  code?: number | null
}

// ---------------------------------------------------------------------------
// 通用分页（docs/04 §3.3：所有列表接口统一 {list,total,page,size}）
// ---------------------------------------------------------------------------

export interface PagedList<T> {
  list: T[]
  total: number
  page: number
  size: number
}

// ---------------------------------------------------------------------------
// 问题审查（SQL 问题闭环）
// ---------------------------------------------------------------------------

export interface SqlReviewItem {
  id: number
  dsId: number
  sessionId: number | null
  messageId: number
  question: string
  generatedSql: string
  /** 后端格式化展示用 SQL（可能缺失；展示仍用 generatedSql） */
  generatedSqlPretty?: string | null
  tablesUsed: string[]
  execStatus: ExecStatus | null
  execError: string | null
  issueTypes: string[]
  userNote: string
  reporterName: string
  status: SqlReviewStatus
  resolutionTypes: string[]
  resolutionNote: string | null
  correctedSql: string | null
  exampleId: number | null
  resolvedBy: string | null
  resolvedAt: string | null
  createdAt: string
  updatedAt: string
}

export interface SqlReviewCounts {
  PENDING: number
  RESOLVED: number
  IGNORED: number
}

export interface SqlReviewListResult extends PagedList<SqlReviewItem> {
  counts: SqlReviewCounts
}

export interface SqlReviewSummary {
  pending: number
  resolved: number
  ignored: number
  total: number
}

export interface SubmitReviewPayload {
  userNote: string
  issueTypes?: string[]
}

export interface AdminReviewFromMessagePayload {
  messageId: number
  userNote: string
  issueTypes?: string[]
}

export interface AdminReviewUpdatePayload {
  status?: SqlReviewStatus
  resolutionTypes?: string[]
  resolutionNote?: string | null
  correctedSql?: string | null
  saveToExample?: boolean
  exampleQuestion?: string | null
  exampleDomain?: string | null
}

export interface SqlReviewExampleResult {
  exampleId: number
  created: boolean
  poolAddedTables?: string[]
  noColumnTables?: string[]
  missingTables?: string[]
}

export interface AdminReviewUpdateResult {
  review: SqlReviewItem
  exampleResult: SqlReviewExampleResult | null
}

// ---------------------------------------------------------------------------
// 会话历史（docs/04 §3.2）
// ---------------------------------------------------------------------------

/** GET /api/chat/sessions 列表项 */
export interface ChatSession {
  id: number
  title: string
  updatedAt: string
  messageCount: number
  /** 会话绑定的知识库 id */
  knowledgeBaseId?: number | null
}

/** 会话中的用户消息（接口实际返回 role=USER 的简化结构） */
export interface SessionUserMessage {
  id: number
  role: 'USER'
  question: string
  createdAt: string
}

/** 会话中的助手消息（完整 ChatMessage + role） */
export interface SessionAssistantMessage extends ChatMessage {
  role: 'ASSISTANT'
}

export type SessionMessage = SessionUserMessage | SessionAssistantMessage

/** GET /api/chat/sessions/{id}/messages 返回 */
export interface SessionMessagesResult {
  list: SessionMessage[]
  total: number
}

// ---------------------------------------------------------------------------
// 字段速查（docs/04 §4）
// ---------------------------------------------------------------------------

export interface DictTable {
  tableName: string
  /** 所属库名（多库业务系统返回，如 wj_pro_epmp） */
  schemaName?: string
  /** 不含库前缀的原始表名（如 m_c_cons） */
  rawTableName?: string
  displayName: string
  tableComment: string | null
  columnCount: number
  isCommon: boolean
}

export type PublicTableItem = DictTable

export interface DictColumn {
  columnName: string
  displayName: string
  dataType: string
  isEnum: boolean
  enumPreview: string | null
}

export interface DictTableColumns {
  tableName: string
  displayName: string
  columns: DictColumn[]
}

export interface DictColumnSearchItem {
  tableName: string
  /** 所属库名（多库业务系统返回） */
  schemaName?: string
  /** 不含库前缀的原始表名 */
  rawTableName?: string
  tableDisplayName: string
  columnName: string
  columnDisplayName: string
  dataType: string
}

// ---------------------------------------------------------------------------
// 管理端：字段字典（docs/04 §5.2）
// ---------------------------------------------------------------------------

/** 审核状态：0 待审 / 1 通过 / 2 拒绝 / 3 人工覆盖 */
export type ReviewStatus = 0 | 1 | 2 | 3

export interface AdminDictTable {
  id: number
  dsId: number
  tableName: string
  /** 所属库名（多库业务系统返回，如 wj_pro_epmp） */
  schemaName?: string
  /** 不含库前缀的原始表名（如 m_c_cons） */
  rawTableName?: string
  businessName: string | null
  tableComment: string | null
  columnCount: number
  pendingCount: number
  isCommon: boolean
  /** 是否在核心表池：1 在池 / 0 不在池 */
  poolStatus?: number
  /** 元数据来源：SQL / DDL / SQL+DDL */
  source?: string
  /** 强制过滤列（逗号分隔，用于超大分区表等防全表扫描） */
  requiredFilterCols?: string | null
  syncAt: string
}

export type TableDictItem = AdminDictTable

/** PUT /api/admin/dict/tables/{id} 请求体 */
export interface TableUpdatePayload {
  businessName?: string
  poolStatus?: number
  isCommon?: boolean
  requiredFilterCols?: string | null
}

export interface AdminDictColumn {
  id: number
  dsId: number
  tableName: string
  columnName: string
  dataType: string
  columnComment: string | null
  businessName: string | null
  aiSuggest: string | null
  reviewStatus: ReviewStatus
  isEnum: boolean
  /** 字段来源：SYNC / AI / GENERATED 等 */
  source?: string
  /** 生成列（不能当普通字段使用） */
  isGenerated?: boolean
  /** 已废弃字段 */
  isDeprecated?: boolean
  syncAt: string
}

export interface AiSuggestResult {
  tablesProcessed: number
  fieldsUpdated: number
  tokensUsed: number
}

export interface BatchReviewResult {
  updated: number
  /** 部分接口（如枚举批量确认）可能不返回 skipped */
  skipped?: number
}

/** PUT /api/admin/dict/columns/{id} 请求体（按需传字段） */
export interface UpdateDictColumnPayload {
  businessName?: string
  reviewStatus?: ReviewStatus
  isEnum?: boolean
}

// ---------------------------------------------------------------------------
// 管理端：数据源与同步（docs/04 §5.1）
// ---------------------------------------------------------------------------

export interface Datasource {
  id: number
  name: string
  dbType: string
  jdbcUrl: string
  username: string
  /** 列表接口返回 **** */
  password: string
  dbSchema: string
  readOnlyChecked: boolean
  isDefault: boolean
  lastSyncAt: string | null
  createdAt: string
}

export interface DatasourcePayload {
  name: string
  jdbcUrl: string
  username: string
  /** 编辑时留空表示不修改密码 */
  password: string
  dbSchema: string
}

export interface DatasourceTestResult {
  ok: boolean
  version: string
  message: string
  readOnly: boolean
}

export interface DictSyncResult {
  tables: number
  columns: number
  elapsedMs: number
}

// ---------------------------------------------------------------------------
// 管理端：系统配置与统计（docs/04 §5.6）
// ---------------------------------------------------------------------------

export interface AdminConfig {
  execVerifyMode: ExecVerifyMode
  dailyTokenBudget: number
  llmModel: string
  llmBaseUrl: string
  llmConfigured: boolean
  /** 实际接口额外返回，可用于页面标题展示 */
  appTitle?: string
}

export interface AdminConfigPayload {
  execVerifyMode: ExecVerifyMode
  dailyTokenBudget: number
  llmModel: string
}

export interface AdminStats {
  /** 后端 M12 起返回：本统计所属知识库 */
  dsId?: number
  /** 核心表池表数 */
  poolTableCount?: number
  todayCalls: number
  todayTokens: number
  todayCost: number
  budget: number
  budgetUsedPct: number
  templateExamples: number
  reviewedColumns: number
  totalColumns: number
  pendingColumns?: number
  glossaryCount: number
  exampleCount?: number
  avgElapsedMs: number
  successRate: number
}

// ---------------------------------------------------------------------------
// 管理端：口径字典（docs/04 §5.4）
// ---------------------------------------------------------------------------

export interface GlossaryItem {
  id: number
  /** 所属知识库：0 = 全局，其他 = 知识库 id */
  dsId?: number
  /** GLOBAL 全局 / KB 本库专属 */
  scope?: 'GLOBAL' | 'KB'
  term: string
  synonyms: string | null
  definition: string
  sqlHint: string | null
  relatedTables: string | null
  enabled: boolean
  createdAt: string
  updatedAt: string
}

export interface GlossaryPayload {
  term: string
  synonyms: string
  definition: string
  sqlHint: string
  relatedTables: string
  enabled: boolean
  /** 0 = 全局；知识库 id = 本库专属 */
  dsId?: number
}

// ---------------------------------------------------------------------------
// 管理端：范例库（docs/04 §5.5）
// ---------------------------------------------------------------------------

export interface ExampleItem {
  id: number
  /** 所属知识库 id */
  dsId?: number | null
  question: string
  sqlText: string
  tablesUsed: string[] | null
  domain: string | null
  /** IMPORT / GENERATED / MANUAL */
  source: string
  verified: boolean
  enabled: boolean
  usageCount: number
  /** 保存/导入时引用了系统不存在的表（M19/M29） */
  missingTables?: string[]
  /** 保存/启用时自动纳入核心池的表（M29） */
  poolAddedTables?: string[]
  /** 字典存在但没有字段、无法自动入池的表（M29） */
  noColumnTables?: string[]
  createdBy: string | null
  createdAt: string
  updatedAt: string
}

export interface ExampleCreatePayload {
  question: string
  sqlText: string
  domain: string
  verified: boolean
}

export interface ExampleUpdatePayload {
  question?: string
  domain?: string
  enabled?: boolean
  verified?: boolean
}

export interface ExampleImportItem {
  id: number
  sqlText: string
  /** 引用了系统不存在的表（M19） */
  missingTables?: string[]
}

/** 批量导入时被拒绝的条目（M29，如 SELECT *） */
export interface ExampleRejectedItem {
  sqlText: string
  reason: string
}

/** 批量导入返回（兼容旧后端直接返回数组；新后端可能返回对象） */
export interface ExampleImportResult {
  items: ExampleImportItem[]
  rejected: ExampleRejectedItem[]
  noColumnTables: string[]
  missingTables: string[]
  poolAddedTables: string[]
  /** 后端是否返回了 M29 表池相关字段（旧后端为 false，前端不展示自动入池文案） */
  hasTablePoolInfo?: boolean
}

/** POST /api/admin/examples/ai-describe 返回（实际接口额外返回 failed） */
export interface ExampleAiDescribeResult {
  updated: number
  tokensUsed: number
  failed?: number
}

// ---------------------------------------------------------------------------
// 管理端：枚举值（docs/04 §5.3）
// ---------------------------------------------------------------------------

export interface EnumItem {
  id: number
  dsId: number
  tableName: string
  columnName: string
  enumValue: string
  enumLabel: string | null
  /** MANUAL / LLM / SAMPLE / INIT */
  labelSource: string
  reviewStatus: number
  rowCount: number | null
  createdAt: string
}

/** 实际接口 skipped 为布尔（是否因已存在而跳过），reason 为说明 */
export interface EnumSampleResult {
  sampled: number
  skipped: boolean
  reason: string | null
}

/** 实际接口额外返回 blank / blankValues / tokensUsed */
export interface EnumAiLabelResult {
  updated: number
  blank: number
  blankValues: string[]
  tokensUsed: number
}

export interface EnumUpdatePayload {
  enumLabel?: string
  reviewStatus?: number
}



// ---------------------------------------------------------------------------
// 多知识库（M5）
// ---------------------------------------------------------------------------

export interface KnowledgeBase {
  id: number
  name: string
  displayName: string
  /** 核心表池中的表数量 */
  poolTableCount: number
  isDefault: boolean
  enabled: boolean
  /** 该业务系统包含的数据库 schema 列表（多库系统返回） */
  schemas?: string[]
  /** 该业务系统包含的数据库 schema 数量 */
  schemaCount?: number
}

export type KnowledgeBaseItem = KnowledgeBase

// ---------------------------------------------------------------------------
// 组织字典（M5）
// ---------------------------------------------------------------------------

export interface OrgItem {
  id: number
  dsId: number
  orgNo: string
  orgName: string
  shortName: string | null
  level: number | null
  parentNo: string | null
  idPath: string | null
  namePath: string | null
  enabled: boolean
}

export interface OrgUpdatePayload {
  orgName?: string
  shortName?: string
  enabled?: boolean
}
// ---------------------------------------------------------------------------
// 问答日志（M6）
// ---------------------------------------------------------------------------

export interface ChatLogItem {
  id: number
  sessionId: number | null
  question: string | null
  sql: string | null
  /** 后端格式化展示用 SQL（语义等同原文，可能缺失；不是数据库原文） */
  sqlPretty?: string | null
  explain: string | null
  /** 失败消息可能没有执行状态/LLM 日志（M31） */
  execStatus: ExecStatus | null
  execError: string | null
  rowCount: number | null
  repairRounds: number
  elapsedMs: number | null
  promptTokens: number | null
  completionTokens: number | null
  cost: number | null
  operatorName: string | null
  createdAt: string | null
  /** 关联的问题审查 id（未转入审查时为空） */
  reviewId?: number | null
  /** 问题审查状态 */
  reviewStatus?: SqlReviewStatus | null
}
// ---------------------------------------------------------------------------
// 中央代码表（M6/M12：epmp 枚举来自 m_p_code，按 code_type 组织）
// ---------------------------------------------------------------------------

export interface CodeItem {
  id: number
  dsId: number
  codeType: string
  codeValue: string
  codeName: string
  parentValue: string | null
  source: string
  reviewStatus: number
  syncAt: string
}

export interface CodeTypeCount {
  codeType: string
  count: number
}
export interface FieldCodeValue {
  value: string
  name: string
}

/** GET /admin/enums/field-codes 返回：字段 → 代码类型映射 + 值 */
export interface FieldCodesResult {
  dsId?: number
  tableName?: string
  columnName?: string
  codeType: string | null
  source: string | null
  list: FieldCodeValue[]
  total?: number
  hint?: string
}
// ---------------------------------------------------------------------------
// 前台枚举速查 / 组织速查（M15）
// ---------------------------------------------------------------------------

export interface DictEnumValue {
  value: string
  name: string
}

export interface DictEnumFieldResult {
  dsId?: number
  tableName?: string
  columnName?: string
  displayName?: string
  codeType: string | null
  resolvedBy: string | null
  list: DictEnumValue[]
  hint?: string
}

export interface DictEnumUsageField {
  tableName: string
  columnName: string
  displayName?: string
}

export interface DictEnumSearchItem {
  codeType: string
  value: string
  name: string
  fields: DictEnumUsageField[]
}

export interface DictEnumTypeItem {
  codeType: string
  valueCount: number
  fieldCount: number
}

export interface DictOrgItem {
  orgNo: string
  orgName: string
  shortName: string | null
  level: number | null
  parentNo: string | null
  namePath: string | null
}
/** 组织树节点（M16） */
export interface DictOrgNode {
  orgNo: string
  orgName: string
  shortName: string | null
  level: number | null
  parentNo: string | null
  namePath: string | null
  matched?: boolean
  childrenCount: number
  children: DictOrgNode[]
}
// ---------------------------------------------------------------------------
// M19：DDL 导入 / 范例同步表池
// ---------------------------------------------------------------------------

export interface DdlColumnPreview {
  columnName: string
  dataType: string
  nullable?: boolean | null
  comment?: string | null
}

export interface DdlPreviewResult {
  tableName: string
  tableComment: string | null
  columns: DdlColumnPreview[]
  warnings: string[]
  tableExists?: boolean
  isDict?: boolean
}

export interface DdlImportResult {
  tableName: string
  columnCount: number
  poolStatus?: number
  warnings?: string[]
}

export interface SyncTablePoolResult {
  addTables: string[]
  /** 新增入池数量（后端未返回明细时由前后池数量推算） */
  addCount?: number
  removeTables: string[]
  missingTables: string[]
  currentPoolCount: number
  afterPoolCount: number
  exampleCount?: number
}