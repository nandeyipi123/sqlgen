# SQLGen 前端（Vue 3 + TypeScript + Vite）

电力营销「问答式 SQL 生成」系统的前端。

当前进度：
- **M1**：脚手架 / 登录 / 路由守卫 / 主布局 / axios 封装 / SSE 客户端 ✅
- **M2**：对话页 + SQL 卡片 + 数据预览 + 阶段进度 + 状态徽章 + dev-only mock ✅
- **M3**：历史会话侧栏 + 字段速查 + 管理端框架 + 字段字典审核 + 数据源 + 系统配置（试跑三档开关） ✅
- **M4**：口径字典 / 范例库 / 枚举值三个知识维护页 + 对话卡片【存为范例】入口 ✅
- **M5**：多知识库切换器 + 表池管理 + 字段审核多库/生成列/废弃标记 + SCHEMA 结构校验档位 + 口径作用域 + 组织字典 ✅
- **M6**：知识库选择贯穿全站（字段速查/审核/枚举/范例/日志/概览均按库过滤，dsId 不支持时自动降级兜底）✅
- **M13 适配**：枚举按代码类型（field-codes / 52 类代码字典）、范例新建/导入/AI 描述带 dsId、历史会话按库合并显示 ✅
- **M15**：前台枚举速查 / 组织速查 + 标准提问（组织编号 + 列清单强制校验/模板） + 管理端代码表枚举编辑 ✅
- **M16**：组织速查改为树形浏览（公司→供电所/服务站、搜索高亮、编号复制、接口不可用兼容组树）✅
- **M17**：删除标准提问表单，改为轻量「提问模板」文本 + 【复制模板】【填入输入框】（发送前硬校验保留）✅
- **M19**：数据源 DDL 导入（预览/确认）、范例库同步表池（dry-run/确认）、保存范例缺表提示 + 前往数据源 ✅
- **M20**：会话栏可拖拽调宽（200~480、持久化、双击复位）+ SQL 卡片优先展示后端 sqlPretty、格式化/原文切换、语法高亮与展开 ✅
- **M21**：隐藏顶部导航「历史会话」入口（**左侧会话侧栏保留**，路由 /history 保留）+ 隐藏提问模板卡片；常量开关可恢复（`SHOW_HISTORY_NAV` / `SHOW_QUESTION_TEMPLATE`）✅
- **M20.1**：SQL 卡片复制/下载改为「当前显示内容」（WYSIWYG：默认复制格式化多行，切原文后复制单行；toast 标明版本）✅
- **M25**：管理端表中文名行内编辑（表池管理 + 字段字典审核，EditPen 图标 → 输入 → 保存/取消，失焦不自动保存）✅`n- **M31**：问答日志 null 字段空值保护（不再渲染崩溃/卡菜单）+ 401 清理 Pinia 后跳登录，修复登录页弹回死循环 ✅`n- **M33-P3（O9）**：SQL 卡片透出 warnings/nullColumns 语义告警（NULL 占位提醒；实时与历史均支持；无告警零变化）✅ 真实联调通过

## 环境要求

- Node.js ≥ 18（本机 v24）
- npm ≥ 9（本机 11）
- 后端 FastAPI 运行在 `127.0.0.1:8080`（前端通过 Vite 代理访问 `/api`）

## 启动

```powershell
cd web
npm install
npm run dev          # http://127.0.0.1:5173
```

默认 `/api` 代理到 `http://127.0.0.1:8080`。需要临时连其他后端（如 mock / 测试环境）时可用环境变量覆盖：

```powershell
$env:SQLGEN_API_TARGET = 'http://127.0.0.1:18080'
npm run dev
```

**后端未启动也能打开界面**：登录页会显示「无法连接服务，请确认后端已启动」的中文提示，不会卡死。

## 登录

| 项 | 默认值（以数据库 `t_app_config` 为准） |
|---|---|
| 前台共享密码 | `sqlgen@2026` |
| 管理员密码 | `admin@2026` |

- 前台登录：使用人姓名（任意，建议填真实姓名，用于历史与统计）+ 共享密码
- 管理后台：顶部「管理入口」→ 输入管理员密码 → `/admin/**`；顶部显示 **管理员验证剩余时间**，过期自动退出并跳管理员登录
- 登录态持久化在 localStorage，刷新页面保持登录；退出会清理前台与管理员 token

## 构建

```powershell
npm run build        # vue-tsc 严格类型检查 + vite build，产物在 dist/
npm run preview      # 本地预览构建产物
npm run type-check   # 只做类型检查
```

## 对话页（`/chat`）

- **历史会话侧栏**（默认 260px，可拖拽调宽 200~480px，宽度记在 `localStorage['sqlgen.chat.sidebarWidth']`，双击拖拽条复位；可折叠）：
  - 会话列表显示标题 / 相对时间（如「3 分钟前」）/ 消息数，当前会话高亮；标题过长单行省略，hover 显示全文
  - 【新建会话】清空消息流；点击会话 → `GET /api/chat/sessions/{id}/messages` 还原历史消息
  - 删除会话（二次确认）；空态「还没有提过问题」
- 输入中文问题（Ctrl + Enter 发送）→ SSE 实时阶段进度：`匹配表结构 → 生成 SQL → 校验字段 → 试跑验证`
  - 阶段数量**按收到的事件动态累加**：`AUTO` 档位 4 个阶段；`OFF` / `MANUAL` 档位不试跑，只有 3 个阶段
- 生成完成后展示 SQL 卡片：
  - CodeMirror 6 只读语法高亮（关键字/字符串/数字/注释分色）；**展示/复制/下载都跟随当前视图（WYSIWYG）**：默认用后端 `sqlPretty` 多行格式化，点【查看原文】可切回 `message.sql` 单行原文；复制的是当前视图内容（toast 会标明「格式化」/「原文」），绝不会拼接后端执行时包的外层 `LIMIT 50`
  - 工具栏显示行数/字符数；长 SQL 提供【展开/收起】（默认限高 360px）
  - `StatusBadge` 四态：`OK` 已验证 / `ERROR` 执行报错 / `SKIPPED` 未验证 / `UNVERIFIED` 待验证
  - `confidence < 0.5` 额外橙色提醒「置信度较低，请核对」
  - 数据预览：`columns[]` + `rows[][]` 动态表格（后端最多 10 行预览），长文本截断 + tooltip，0 行显示「查询成功但返回 0 行」
  - 行数按契约 §3.3 的 `rowCountCapped` 显示：`true` → 「2000+ 行（已截断）」，`false` → 「1,247 行」，**不用 `rowCount === 2000` 判断**
  - 口径解释 `explain`、假设 `assumptions`、涉及的表 `tables`
  - `UNVERIFIED`（MANUAL 档位）显示【验证一下】，调用 `POST /api/chat/messages/{id}/verify` 刷新卡片
  - `SKIPPED` 若带 `execError`（业务库连不上），以灰色未验证 + 小字原因展示，不当作 SQL 写错
- 追问：自动携带 `sessionId`（首次提问为空，从第一个 SSE 事件获取）
- 【存为范例】：卡片底部次级按钮，可编辑问题描述后调 `POST /api/chat/messages/{id}/save-example`，沉淀为 few-shot 范例
- 失败：`event:error` → 红色错误气泡 +【重试】（当前轮绝不保留旧 SQL）；`code=429`（额度用尽）不显示重试，提示联系管理员；生成中可【停止】（AbortController）

### 开发 mock（后端 chat 接口就绪前）

问答接口在浏览器内由 `src/mocks/chat.ts` 回放，**事件格式严格按 `docs/04 §3.1`**（4 个 `stage` + 1 个 `result`）。

```powershell
cd web
Copy-Item .env.development.local.example .env.development.local
npm run dev          # 输入区下方出现 MOCK 场景切换条
```

`.env.development.local` 已被 `.gitignore` 忽略；后端接口就绪后删掉该文件（或删掉 `VITE_USE_MOCK=true`）即切回真实后端。

| mock 场景 | 对应真实情况 | 页面表现 |
|---|---|---|
| 正常出数 | `execStatus=OK`（AUTO 4 阶段） | 绿色已验证 + 数据表格（10 行预览 / 共 20 行） |
| 查询成功 0 行 | `OK` + `rowCount=0` | 空态「查询成功但返回 0 行」 |
| 执行报错 | `ERROR` | 橙色执行报错 + MySQL 错误原文 |
| 低置信度 | `OK` + `confidence=0.42` | 额外橙色「置信度较低，请核对」 |
| OFF 未验证(3 阶段) | `SKIPPED`（OFF 档位） | 3 个阶段、灰色未验证 + 无数据预览（不调用 verify） |
| 待验证(手动) | `UNVERIFIED`（MANUAL 档位，3 阶段） | 蓝色待验证 +【验证一下】按钮 |
| 业务库不可用 | `SKIPPED` + `execError` | 灰色未验证 + 小字连接错误原因 |
| 截断(2000+) | `rowCount=2000` + `rowCountCapped=true` | 「2000+ 行（已截断）」+ 10 行预览 |
| 额度用尽(429) | `event:error` + `code=429` | 红色错误气泡，无【重试】，提示联系管理员 |
| 生成失败(error) | `event:error`（非 429） | 红色错误气泡 +【重试】，无旧 SQL |

> mock 只在前端层回放事件，真实网络层的粘包/半包解析由 `utils/sse.ts` 负责；生产构建会通过 `import.meta.env.DEV` 静态剔除全部 mock 代码（已验证 `dist/` 不含 mock 字符串）。

## 字段速查（`/dict`）

- 顶部搜索框：按表名 / 表中文名 / 字段名 / 字段中文名搜索；支持「只看常用表」
- 结果分两组：「表」卡片（表名 + 中文名 + 字段数 + 常用标记）和「字段」列表（所属表 / 字段名 / 中文名 / 类型）
- 点表卡片 → 抽屉展示全部字段（含枚举含义 tooltip），可一键复制字段名

## 管理端（`/admin/**`，需管理员密码）

左侧菜单：管理概览 / 数据源 / 字段字典审核 / 枚举值 / 口径字典 / 范例库 / 系统配置 / 用量与成本 / 问答日志
（统计与问答日志为 M5 占位页）

### 口径字典 `/admin/glossary`（M4）

- 顶部常驻说明：口径会随每次提问注入 prompt，修改后**下次提问立即生效**
- 列表：术语 / 同义词 / 定义（超 60 字截断 + tooltip）/ SQL 片段（等宽 + 复制）/ 关联表 / 启用开关 / 编辑 / 删除
- 新增/编辑弹窗：术语（必填 ≤64 字）、同义词、定义（必填）、SQL 片段、关联表、启用
- 删除二次确认「删除后模型将不再遵守该口径，确定？」；保存后立即重新拉取列表
- 当前演示库 17 条（含客户数 / 欠费率 / 欠费用户占比 / 供电所归属 / 账期 / 环比 / 平均电价）

### 范例库 `/admin/examples`（M4）

- few-shot 语料管理：列表含问题描述 / 业务域 / 来源 / 已验证 / 启用 / 使用次数；SQL 支持展开查看与复制
- 筛选：业务域、启用状态、关键词；问题为空的记录标「待补描述」
- 【批量导入】粘贴多段 SQL（分号或空行分隔），前端实时统计识别条数
- 【AI 生成描述】真实调用 `/api/admin/examples/ai-describe`，结果返回生成条数 / tokens / 失败条数
- 新增/编辑（问题描述必填、业务域、启用、已验证）、删除二次确认；当前演示库 20 条

### 枚举值 `/admin/enums`（M4）

- 左侧枚举字段列表（来自 `is_enum=1`，显示 表.字段 + 中文名 + 已有条数），右侧为取值表格
- 列：值 / 中文含义（弹窗显式保存）/ 来源（人工/AI/采样）/ 审核状态 / 行数
- 【采样最新取值】真实查询业务库；【AI 标注含义】真实调用大模型并显示建议条数 / tokens
- 勾选 →【批量确认】【批量拒绝】，反馈「已确认 X 条，跳过 Y 条」；顶部常驻「AI 建议仅供参考，请核对后确认」
- 当前演示库 28 条枚举值、10 个枚举字段

### 管理概览 `/admin`

今日问答 / tokens / 估算费用 / 成功率、知识库审核进度（含 `pendingColumns` 待审计数）、当前试跑档位、快捷入口。

### 字段字典审核 `/admin/dict`（M3 核心）

- 左：表列表（待审橙色角标「待审 N / 共 M」、表名搜索）；右：字段表格
- 列：字段名 / 类型 / 库内注释 / **AI 建议** / **中文名**（只读展示 +【编辑】）/ 状态 / 是否枚举
- 状态筛选：全部 / 待审 / 已通过 / 已拒绝
- **无自动保存**：所有修改（中文名、是否枚举）都通过【改】弹窗，点【保存】才提交（`reviewStatus=3` 人工覆盖）
- 单行【通过】/【拒绝】；勾选多行 →【批量通过】/【批量拒绝】，确认框明确提示「不会修改已填写的中文名」，完成后 toast 返回「已通过 X 条，跳过 Y 条」并重新拉取真实状态
- 中文名**空值禁止保存**：提示「中文名不能为空；如需清除该字段的中文名，请点【拒绝】」
- 【AI 生成中文名草案】：确认框提示消耗 tokens → 调 `POST /api/admin/dict/ai-suggest` → 显示处理表数 / 字段数 / tokens
- 写请求 payload 约束（已在 E2E 中审计）：PUT 仅含 `businessName/reviewStatus/isEnum`；批量仅含 `ids/reviewStatus`，绝不上送 `aiSuggest` 或整行对象

### 数据源 `/admin/datasource`

列表 + 新建 / 编辑（密码留空表示不改）/ 删除；【测试连接】显示版本与「✔ 只读账号」徽章；【同步字典】显示表数 / 字段数 / 耗时，并提示不会覆盖已填中文名。

### 系统配置 `/admin/config`（试跑四档开关）

- `AUTO` 自动试跑（最准，默认）/ `MANUAL` 手动验证（省成本）/ `SCHEMA` 仅结构校验（EXPLAIN，无数据）/ `OFF` 只生成不试跑（成本最低）
- 日 token 预算输入 + 今日用量进度条（来自 `/api/admin/stats`）
- 模型名可编辑；API Key 只读，仅显示已配置/未配置
- 【保存配置】后重新拉取 GET 接口回读；切到 OFF 会弹二次提醒「之后生成的 SQL 标记未验证且无预览」
- **`SCHEMA_OK` 卡片**：显示蓝色「结构已校验」+ 小字「仅校验表字段是否存在，未验证数据正确性」，**不渲染数据预览区、不显示行数**

## 多知识库（M5）

- **顶部知识库切换器**：前台/管理端顶栏均可切换（本地示例库 9 表 / 营销库 epmp 84 表）
  - 只对**新会话**生效；会话建立后知识库锁定，切换会提示「先新建会话」；追问换库后端返回 400
  - 历史会话/消息列表显示所属知识库标签，会话卡片、字段审核、表池、口径、组织字典均跟随当前知识库
- **表池管理 `/admin/table-pool`**：84 张表，搜索 + `m_c*/m_e*/m_a*/m_g*/m_r*` 前缀筛选、单行/批量纳入与移出（移出二次确认），顶部显示核心池数量与 50~150 建议
- **字段字典审核**：支持按知识库切换（epmp 135 个待审字段）；新增「生成列」灰色标签、「已废弃」删除线 + 标签
- **口径作用域**：列表加「作用域」列（全局 / 本库），筛选 全部/全局/本库，新增/编辑可选作用域
- **组织字典 `/admin/orgs`**：831 条组织单位，按名称/org_no/简称搜索，分页；行内编辑单位名称/简称/启用（只提交改动字段）

## 截图（`web/screenshots/`，给甲方演示用）

| 文件 | 内容 |
|---|---|
| `01-chat-success.png` | 对话页成功态（SQL 卡片 + 数据预览 + 历史侧栏） |
| `02-dict.png` | 字段速查 |
| `03-admin-overview.png` | 管理概览 |
| `04-admin-dict.png` | 字段字典审核（待审 + AI 建议） |
| `05-admin-datasource.png` | 数据源 |
| `06-admin-config.png` | 系统配置（试跑档位） |
| `07-admin-glossary.png` | 口径字典（含欠费率等业务口径） |
| `08-admin-examples.png` | 范例库（few-shot 语料） |
| `09-admin-enums.png` | 枚举值（c_khxx.gds 5 个值带中文含义） |
| `10-kb-switcher.png` | 知识库切换器（本地示例库 / 营销库 epmp） |
| `11-table-pool.png` | 表池管理（84 张表、核心池、前缀筛选） |
| `12-review-scoped.png` | SCHEMA 档位对话卡片（结构已校验、无数据预览） |
| `13-admin-orgs.png` | 组织字典（831 条组织单位） |
| `27-chat-clean.png` | M21 精简：保留左侧会话栏，隐藏顶部「历史会话」入口与提问模板卡片 |
| `28-inline-table-name.png` | M25 表中文名行内编辑（表池管理，编辑中状态） |`n| `29-auto-pool.png` | M29 新增案例自动入池提示 |`n| `30-import-rejected.png` | M29 批量导入 SELECT * 被拒绝明细 |`n| `31-chat-log-null-cost.png` | M31 问答日志 null-cost 行正常渲染（状态/费用 —，可展开） |`n| `32-o9-warnings.png` | O9 SQL 卡片 warnings 告警条（mock 验证，2 项需留意） |`n| `33-o9-real-warnings.png` | O9 真实联调：营销库 NULL 占位 + LIMIT 告警（2 项需留意，不重复） |`n| `34-o9-real-no-warning.png` | O9 真实联调：无告警题 SQL 卡片零告警条 |

## 目录结构

```
web/
├─ src/
│  ├─ api/                 # 接口层
│  │  ├─ http.ts           # axios 实例：Bearer 注入、{code,msg,data} 解包、401/403 跳登录、isApiNotFound
│  │  ├─ auth.ts           # 登录 / 管理员登录 / 退出
│  │  ├─ chat.ts           # 问答 SSE 流 + 手动验证 + 存为范例（dev mock 分流）\n│  │  ├─ knowledge.ts      # 知识库列表（多知识库切换）\n│  │  ├─ dict.ts           # 字段速查（按知识库查询 + dsId 降级兜底）
│  │  ├─ session.ts        # 会话列表 / 消息 / 删除
│  │  ├─ dict.ts           # 字段速查
│  │  ├─ admin.ts          # 字段字典 / 数据源 / 表池 / 口径 / 组织 / 配置 / 统计
│  │  ├─ health.ts         # GET /api/health
│  │  └─ types.ts          # 契约数据类型（逐字对齐 docs/04）
│  ├─ components/
│  │  ├─ StageProgress.vue # 动态阶段进度（已完成/进行中/失败 + elapsed）
│  │  ├─ SqlCodeBlock.vue  # CodeMirror 6 只读高亮 + 复制 + 下载 .sql
│  │  ├─ DataTable.vue     # columns + rows 动态表格（截断/tooltip/空态/2000+）
│  │  ├─ StatusBadge.vue   # execStatus 四态 + 低置信度提醒
│  │  └─ PagePlaceholder.vue
│  ├─ layouts/             # FrontLayout（前台顶栏）/ AdminLayout（管理端侧栏 + 管理员倒计时）
│  ├─ mocks/chat.ts        # ⚠️ dev-only mock（生产构建剔除）
│  ├─ router/              # 路由 + 守卫（/admin/** 需 adminToken，过期自动清理）
│  ├─ stores/              # Pinia：auth（双 token / 姓名 / 过期时间）+ knowledge（当前知识库 / 会话锁，全站共用）
│  ├─ styles/              # 全局基础样式（内部工具风格）
│  ├─ types/               # 前端 UI 类型（ChatTurn 等）
│  ├─ utils/
│  │  ├─ auth-storage.ts   # token / 姓名 / 管理员过期时间本地存储
│  │  ├─ clipboard.ts      # 复制（Clipboard API + execCommand 兜底）
│  │  ├─ format.ts         # 行数 / 耗时 / 相对时间 / 倒计时 / 文件名
│  │  └─ sse.ts            # ⭐ SSE 客户端（fetch + ReadableStream 手写解析）
│  ├─ views/               # Login / Chat / History / Dict / admin/* / dev/SseTest
│  ├─ App.vue              # Element Plus 中文 locale
│  └─ main.ts
├─ screenshots/            # 34 张演示截图（6 M3 + 3 M4 + 4 M5 + 3 M6 + 3 M15 + 1 M16 + 2 M19 + 4 M20 + 1 M21 + 1 M25 + 2 M29 + 1 M31 + 3 O9）
├─ .env.development.local.example
├─ vite.config.ts          # 端口 5173，/api → http://127.0.0.1:8080
└─ README.md
```

## SSE 客户端（`src/utils/sse.ts`）

**不能用 `EventSource`**：它只支持 GET，无法带 `Authorization` 请求头，而问答接口是
`POST /api/chat/messages` + `Bearer <userToken>`。因此用 `fetch` + `response.body.getReader()`
+ `TextDecoder` 手写逐行解析。

```ts
import { ssePost, isAbortError } from '@/utils/sse'

const controller = new AbortController()

await ssePost('/api/chat/messages', { sessionId: 12, question: '上个月城东供电所的欠费客户清单' }, {
  signal: controller.signal,
  onEvent: ({ event, data }) => {
    if (event === 'stage') {
      const payload = JSON.parse(data) // {stage, msg, sessionId, messageId}
    }
    if (event === 'result') {
      const payload = JSON.parse(data) // {sessionId, message:{...}}
    }
  },
  // 契约要求：收到 result/error 后立即关闭连接，释放后端 SseEmitter
  shouldStop: ({ event }) => event === 'result' || event === 'error',
})

// 用户点「停止」：controller.abort() → ssePost 抛 AbortError
```

已处理的关键点：

| 场景 | 处理方式 |
|---|---|
| 粘包（一个 chunk 多个事件） | `SseParser` 一次 feed 返回多个事件 |
| 半包（一个事件拆到两个 chunk） | 行缓冲，只有见到换行符才解析一行 |
| `\r\n` 被拆开 | 末尾单独 `\r` 先等待下一个 chunk |
| `event:` / `data:` 成对、空行分隔 | 状态机解析，忽略注释行与未知字段 |
| 收到 `result` 主动断开 | `shouldStop` + `finally { reader.cancel() }` |
| 90 秒无事件 | 空闲超时，抛中文超时错误 |
| 后端未启动 | 抛「无法连接服务，请确认后端已启动（http://127.0.0.1:8080）」 |

### 自测页（仅开发环境）

`npm run dev` 后访问 **http://127.0.0.1:5173/dev/sse**：

1. **纯解析器用例**：粘包 / 半包 / 拆行 / CRLF / 注释 / EOF 收尾等 11 条用例，不依赖后端
2. **在线流式测试**：直连真实后端 SSE 接口，可观察事件到达时序、中途主动断开

> 该路由仅在 `import.meta.env.DEV` 下注册，`npm run build` 的生产产物不包含此页面。

## 契约对齐说明（web 侧）

- 接口字段逐字对齐 `docs/04-接口契约.md`；响应中的未知字段忽略（契约允许后端多返回字段）
- 字段字典接口：契约以 camelCase 为准（`tableName` / `reviewStatus`），实际后端目前用 snake_case；`api/admin.ts` **同时发送两种参数**，后端修好后自动收敛
- `/api/admin/datasources` 兼容 `{list:[...]}` 与旧裸数组两种返回
- 管理端接口 404 时页面显示「接口开发中」友好提示，不白屏
- 前端不拼 prompt、不判断 SQL 合法性；业务页面不写死假数据，仅开发 mock 按契约回放且生产构建剔除
