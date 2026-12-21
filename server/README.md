# server · 后端服务（FastAPI）

电力营销「问答式 SQL 生成」系统的后端。当前完成：

- **M1**：骨架 + 登录鉴权 + 数据库迁移 + LLM 客户端
- **M2**：生成流水线（schema → prompt → 校验 → 只读试跑 → 自动修复）+ SSE + 会话落库
- **M3**：知识库管理接口（数据源/字典同步/AI 补中文名/审核/枚举/口径/范例/配置/统计/日志）+ 离线评测 + 演示数据重置

---

## 1. 技术栈与目录

| 项 | 用了什么 |
|---|---|
| 语言 | Python **3.12**（用 uv 固定版本，系统 3.15 太新很多库没预编译包） |
| Web | FastAPI + uvicorn |
| ORM / 迁移 | SQLAlchemy 2.0（同步）+ Alembic |
| 校验 | Pydantic v2 |
| 大模型 | httpx 同步直连 DeepSeek（**不引 LangChain**） |
| 数据库驱动 | PyMySQL + cryptography |
| 密码 | bcrypt |

```
server/
├─ pyproject.toml            # 依赖清单
├─ .python-version           # 3.12
├─ .env.example              # 配置示例（复制成 .env 用）
├─ alembic.ini               # Alembic 配置（连接串从 .env 读）
├─ alembic/
│  ├─ env.py                 # 迁移运行环境
│  └─ versions/
│     ├─ 0001_init.py        # 建 11 张表（以 docs/08-数据库DDL.sql 为准）
│     └─ 0002_seed.py        # 种子：配置项 + 5 段提示词
├─ app/
│  ├─ main.py                # 应用入口：CORS、统一异常、请求日志、路由
│  ├─ core/
│  │  ├─ config.py           # 读 .env
│  │  ├─ db.py               # 两个引擎：平台库读写 + 业务库只读
│  │  ├─ app_config.py       # 读 t_app_config（数据库优先，.env 兜底）
│  │  ├─ crypto.py           # Fernet 加密数据源密码（APP_SECRET_KEY）
│  │  ├─ security.py         # bcrypt + 进程内 token + require_user / require_admin
│  │  ├─ response.py         # 统一响应 {code,msg,data}
│  │  ├─ schemas.py          # 接口 JSON 小驼峰基类
│  │  ├─ errors.py           # 业务异常（400/401/403/429）
│  │  └─ time_utils.py       # 统一 Asia/Shanghai 时间
│  ├─ models/                # 11 张表的 ORM 模型
│  ├─ api/
│  │  ├─ auth.py             # 登录 / 管理员登录 / 退出
│  │  ├─ health.py           # 健康检查
│  │  ├─ chat.py             # 提问(SSE) / 会话列表 / 消息 / 删除 / 手动验证
│  │  ├─ dict.py             # 前台只读字典（表/字段/搜索）
│  │  ├─ admin_datasource.py # 管理端：数据源 CRUD + 连接测试 + 字典同步
│  │  ├─ admin_knowledge.py  # 管理端：字段审核/AI 中文名/枚举/口径
│  │  ├─ admin_example.py    # 管理端：范例 CRUD/导入/AI 描述
│  │  └─ admin_system.py     # 管理端：配置/提示词/统计/日志
│  ├─ services/
│  │  ├─ llm_client.py       # DeepSeek 客户端（重试、预算、写日志）
│  │  ├─ schema_context.py   # schema 知识库缓存 + 拼注入文本 + 字段白名单
│  │  ├─ prompt_builder.py   # 拼 GENERATE / REPAIR 提示词（含 token 截断）
│  │  ├─ example_service.py  # 范例库 2-gram 检索打分
│  │  ├─ example_admin.py    # 范例库管理（导入/AI 描述）
│  │  ├─ datasource_service.py # 数据源 CRUD/连接测试/元数据同步
│  │  ├─ dict_service.py     # 字段字典查询/审核/AI 补中文名
│  │  ├─ enum_service.py     # 枚举采样/AI 标注/审核
│  │  ├─ system_service.py   # 配置/提示词/统计/日志
│  │  ├─ sql_guard.py        # sqlglot 硬校验（单语句/危险词/表字段白名单）
│  │  ├─ exec_verifier.py    # 只读试跑（外层 LIMIT、10s 超时、预览 10 行）
│  │  ├─ orchestrator.py     # ★ 生成流水线（同步生成器 + SSE 事件）
│  │  ├─ llm_json.py         # 模型 JSON 输出容错解析
│  │  └─ text_utils.py       # token 粗估 / 中文 2-gram
│  └─ tools/
│     ├─ llm_check.py        # 大模型连通性自检脚本
│     ├─ pipeline_check.py   # 流水线自检 / 幻觉字段修复演示
│     ├─ eval_run.py         # 离线评测（30 条，产出标记报告）
│     └─ reset_demo_data.py  # 演示前清空会话/消息/LLM 日志
├─ docs/
│  ├─ M2-流水线验证记录.md    # M2 真实问题/档位/修复的验证记录
│  └─ 07-评测报告.md          # eval_run 自动生成的评测报告
└─ tests/                    # pytest（76 个用例）
```

---

## 2. 第一次运行（Windows）

> 下面的命令都在 **`server` 目录**里执行（项目根的 `scripts/`、`web/` 不用动）。

```powershell
# ① 确认 MySQL 已启动（在项目根目录执行）
.\scripts\start-mysql.ps1

# ② 装依赖（会自动创建 .venv，使用 Python 3.12）
cd server
uv sync

# ③ 准备配置：复制一份 .env 填自己的值
copy .env.example .env
#   没有 DEEPSEEK_API_KEY 也能启动，只是生成功能不可用

# ④ 建表 + 写种子数据
uv run alembic upgrade head

# ⑤ 启动服务
uv run uvicorn app.main:app --reload --port 8080
```

启动后打开：

- 接口文档（可点着测）：<http://127.0.0.1:8080/docs>
- 健康检查：<http://127.0.0.1:8080/api/health>

**初始密码**（存在平台库 `t_app_config`，bcrypt 哈希）：

| 用途 | 密码 | 有效期 |
|---|---|---|
| 普通登录（还要填使用人姓名） | `sqlgen@2026` | 12 小时 |
| 管理员登录 | `admin@2026` | 1 小时 |

---

## 3. 怎么验证 M1 做完了

### 3.1 健康检查

```powershell
curl.exe http://127.0.0.1:8080/api/health
```

未配置 API Key 时返回（`llmConfigured=false` 是**正确**的）：

```json
{"code":0,"msg":"ok","data":{"status":"UP","version":"0.1.0","llmConfigured":false,"execVerifyMode":"AUTO"}}
```

### 3.2 登录拿 token

```powershell
$body = @{ password = 'sqlgen@2026'; operatorName = '张三' } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8080/api/auth/login `
  -Method Post -ContentType 'application/json; charset=utf-8' `
  -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

用返回的 token 访问接口（本轮只有退出登录会用到）：

```powershell
curl.exe -X POST http://127.0.0.1:8080/api/auth/logout -H "Authorization: Bearer <token>"
```

密码错误时 HTTP 仍是 200，但响应体是 `{"code":400,"msg":"密码错误，请重新输入",...}`——前端看 `code` 判断。

### 3.3 跑测试（58 个用例，含登录 / health / 数据库 / LLM mock / 校验 / 试跑 / 流水线）

```powershell
uv run pytest -v
```

> 测试会自动执行 `alembic upgrade head`，所以本机 MySQL 要先启动、`.env` 里的库账号要能连。
> 知识库（`t_table_dict` 等）未导入时，依赖 schema 的测试会自动 skip。

### 3.4 大模型自检（需要先配 Key）

```powershell
uv run python -m app.tools.llm_check
```

- 没配 `DEEPSEEK_API_KEY`：打印提示并**以退出码 0 结束**（不算失败）
- 配了：打印模型回复；调用失败退出码 1

### 3.5 流水线自检（真实调用大模型，会消耗 token）

```powershell
# 真实问一句，打印阶段事件 + SQL + 数据预览
uv run python -m app.tools.pipeline_check "上个月城东供电所的欠费客户清单"

# 幻觉字段自动修复演示（大模型用固定假数据，校验/试跑是真的）
uv run python -m app.tools.pipeline_check --repair-demo
```

### 3.6 离线评测（30 条，真实调用大模型 + 只读试跑）

```powershell
# 全量评测，报告写到 server/docs/07-评测报告.md（不写用户会话历史）
uv run python -m app.tools.eval_run

# 只跑 5 条 / 只跑 EASY
uv run python -m app.tools.eval_run --limit 5
uv run python -m app.tools.eval_run --difficulty EASY

# 保存本次汇总 + 和上一版对比（报告里自动生成 v1 vs v2 对比表）
uv run python -m app.tools.eval_run --save-json docs/.eval-v2.json --compare docs/.eval-baseline.json --label "v2"
```

自动判定：可执行 / 表命中 / 字段命中 / 片段命中，按 EASY/MEDIUM/HARD 分层统计一次成功率与修复后成功率。
> 自动口径 ≠ 业务口径正确率，业务数字仍需人工核对（用 `server/docs/人工抽检-10题.md` 这种材料人工判）。

### 3.7 演示前清理（清空会话/消息/LLM 日志，知识库不动）

```powershell
uv run python -m app.tools.reset_demo_data          # 预览
uv run python -m app.tools.reset_demo_data --yes    # 执行
```

---

## 4. 已实现的接口（M1 + M2 + M3）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | `{password, operatorName}` → `{token, operatorName, role, expireAt}`，`role` 为 `USER` |
| POST | `/api/auth/admin-login` | `{password}` → `{adminToken, expireAt}` |
| POST | `/api/auth/logout` | 作废当前 token（普通/管理员 token 都可以） |
| GET | `/api/health` | `{status, version, llmConfigured, execVerifyMode}` |
| POST | `/api/chat/messages` | **SSE 流式问答**：`{sessionId?, question}` → `event: stage/result/error` |
| GET | `/api/chat/sessions?page&size` | 我的会话列表 `{list, total, page, size}` |
| GET | `/api/chat/sessions/{id}/messages` | 会话全部消息（USER + ASSISTANT） |
| DELETE | `/api/chat/sessions/{id}` | 删除会话及其消息 |
| POST | `/api/chat/messages/{id}/verify` | MANUAL 档位手动试跑 → `{execStatus, rowCount, columns, rows, execError}` |
| POST | `/api/chat/messages/{id}/save-example` | 存为范例 `{question?, domain?}` → `{exampleId}`（source=GENERATED、幂等、不改表） |

约定（详见 `docs/04-接口契约.md`）：

- 统一响应体 `{"code":0,"msg":"ok","data":...}`；400/429/500 用 HTTP 200，401/403 用对应状态码
- JSON 字段一律**小驼峰**（`operatorName`、`execVerifyMode`），数据库列名是下划线（`operator_name`）
- 时间格式 `yyyy-MM-dd HH:mm:ss`，统一北京时间，前端不做时区转换
- token 存在进程内字典：**重启后端需要重新登录**（一期可接受）

### 4.1 生成流水线（`services/orchestrator.py`）

```
用户问题
  ↓ RECALL      拼 schema（只注入已审核字段/枚举）+ 命中口径 + 检索范例 top3 + 最近 2 轮历史
  ↓ GENERATING  DeepSeek 生成 {"sql","explain","assumptions","tables","confidence"}
  ↓ VALIDATING  sql_guard：单条 SELECT、危险词黑名单、sqlglot 抽表/字段与白名单比对
  │               ↳ 幻觉字段 → REPAIR 回灌（最多 1 次）
  ↓ VERIFYING   按 execVerifyMode：
  │               AUTO   → 只读库执行 SELECT * FROM (原SQL) _v LIMIT 2001（原 SQL 不改）
  │                        ↳ 报错 → REPAIR 回灌（最多 2 次）；连不上库 → SKIPPED 降级
  │               MANUAL → UNVERIFIED（等用户点【验证一下】）
  │               OFF    → SKIPPED（完全不碰业务库）
  ↓ result       SSE 推送 SQL + 口径解释 + 前 10 行数据 + 行数 + 修复轮数，并写 t_chat_message
```

其它要点：

- 全局并发 `threading.Semaphore(5)`，单次问答总时限 90 秒
- 当日 token 超过 `daily_token_budget` → 返回 `code=429` 语义错误，**不创建会话**
- 试跑外层包装只用于执行；返回给前端的 `message.sql` 是模型原始 SQL（复制可直接用）
- 已审核字段才进 prompt 和字段白名单；`c_bdzz` 的 6 个待审字段故意不注入（M3 演示用，已有 AI 草案可在管理端一键通过）

### 4.2 SSE 事件格式

```
event: stage
data: {"stage":"RECALL","msg":"正在匹配表结构...","sessionId":12,"messageId":null}

event: result
data: {"sessionId":12,"message":{"id":101,"sql":"...","execStatus":"OK","rowCount":3,...}}

event: error
data: {"msg":"...","messageId":101,"retryable":true,"code":400}
```

- 每个 `data` 都是**单行 JSON**（后端用 `json.dumps` 保证）
- `stage` 顺序：`RECALL → GENERATING → VALIDATING → VERIFYING`（OFF/MANUAL 没有 VERIFYING）
- `execStatus`：`OK` / `ERROR` / `SKIPPED` / `UNVERIFIED`
- `rowCount` 最多 2000；实际超过 2000 行时 `rowCountCapped=true`（前端显示"2000+"）

### 4.3 M3 管理端接口（全部需要 `adminToken`）

| 分组 | 接口 |
|---|---|
| 数据源 | GET/POST `/api/admin/datasources`；PUT/DELETE `/{id}`；POST `/{id}/test`；POST `/api/admin/dict/sync` |
| 字段字典 | GET `/api/admin/dict/tables`；PUT `/dict/tables/{id}`；GET/PUT `/dict/columns`；POST `/dict/columns/batch-review`；POST `/dict/ai-suggest` |
| 枚举 | GET `/api/admin/enums`；POST `/enums/sample`、`/enums/ai-label`、`/enums/batch-review`；PUT `/enums/{id}` |
| 口径 | GET/POST `/api/admin/glossary`；PUT/DELETE `/{id}` |
| 范例 | GET/POST `/api/admin/examples`；PUT/DELETE `/{id}`；POST `/examples/import`、`/examples/ai-describe` |
| 配置/运维 | GET/PUT `/api/admin/config`；GET/PUT `/api/admin/prompts`；GET `/api/admin/stats`；GET `/api/admin/logs/llm`、`/logs/chat` |
| 前台字典（`userToken`） | GET `/api/dict/tables`、`/api/dict/tables/{tableName}/columns`、`/api/dict/columns` |

注意：

- 所有**查询参数用小驼峰**：`tableName`、`reviewStatus`、`execStatus`、`commonOnly`
- 数据源密码用 Fernet 加密存 `password_enc`，接口只返回 `****`（连接串里的密码也替换成 `***`）
- 审核通过/修改字段、同步字典之后后端会自动 `schema_context.refresh()`，下一次提问立即生效

---

## 5. 数据库（平台库 `sqlgen`）

迁移会建 **11 张表**（DDL 以 `docs/08-数据库DDL.sql` 为唯一依据）：

`t_app_config` / `t_datasource` / `t_table_dict` / `t_column_dict` / `t_column_enum` /
`t_glossary` / `t_sql_example` / `t_chat_session` / `t_chat_message` /
`t_llm_call_log` / `t_prompt_template`

种子数据（`0002_seed.py`）：

- `t_app_config`：登录/管理员密码（bcrypt，**迁移时现算**）、`exec_verify_mode=AUTO`、
  `daily_token_budget=2000000`、`llm_model=deepseek-chat`、`llm_base_url`、`app_title`
- `t_prompt_template`：从 `seed/prompt-v1.json` 导入 5 段提示词
  （GENERATE / REPAIR / COLUMN_NAMING / ENUM_LABELING / EXAMPLE_DESCRIBE）

**配置读取顺序**：数据库 `t_app_config` 优先，`.env` 兜底。所以管理员在后台改了配置立即生效。

**数据源密码**：`t_datasource.password_enc` 用 Fernet 加密，密钥是 `.env` 的 `APP_SECRET_KEY`
（默认值只适合本地开发）。换密钥后老数据源密码需要重填一次。

### 重置数据库（改坏了重来）

```powershell
# 用 root 重建空库（会删掉所有数据，谨慎）
D:\study\App\Mysql\bin\mysql.exe -uroot -proot123 -e "DROP DATABASE IF EXISTS sqlgen; CREATE DATABASE sqlgen DEFAULT CHARSET utf8mb4;"
uv run alembic upgrade head
```

### 改登录密码

```powershell
# 生成新哈希
uv run python -c "import bcrypt; print(bcrypt.hashpw(b'新密码', bcrypt.gensalt()).decode())"
```

把输出写进 `t_app_config` 里 `login_password` 的 `config_value` 即可（管理员密码同理改 `admin_password`）。

---

## 6. 大模型调用（`services/llm_client.py`）

```python
from app.services.llm_client import llm_client

result = llm_client.chat([{"role": "user", "content": "请输出 json"}], json_mode=True, call_type="GENERATE")
if result.ok:
    print(result.content, result.prompt_tokens, result.completion_tokens, result.elapsed_ms)
else:
    print(result.error)
```

- 地址：`{LLM_BASE_URL}/chat/completions`，默认 `https://api.deepseek.com`
- 参数：`model=deepseek-chat`、`temperature=0`、`max_tokens=2048`
- `json_mode=True` 会加 `response_format={"type":"json_object"}`（提示词里必须出现 "json" 字样）
- 超时 60 秒；429 / 5xx / 网络错误重试 2 次，退避 1s、2s；其它 4xx 不重试
- 每次调用写一条 `t_llm_call_log`（**服务端实际返回的 model**、tokens、耗时、成败、费用估算）
- 注意：请求 `deepseek-chat` 时服务端可能返回 `deepseek-flash`（别名映射），日志记录实际值，不要硬编码模型名
- 当日累计 tokens ≥ `daily_token_budget` 时抛 `BudgetExceededError`（接口层转成 code=429 语义）

---

## 7. 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| 启动报连库失败 | MySQL 没启动。在项目根执行 `.\scripts\start-mysql.ps1` |
| 登录提示"系统尚未初始化" | 没跑迁移。执行 `uv run alembic upgrade head` |
| `/api/health` 里 `llmConfigured=false` | 没配 `DEEPSEEK_API_KEY`，属正常；生成功能不可用，其它接口正常 |
| 端口 8080 被占用 | 换端口启动：`uv run uvicorn app.main:app --port 8081` |
| `uv sync` 很慢 | 首次要下载依赖，之后有缓存会快很多 |
| 迁移中断留下半成品表 | 按 §5 的"重置数据库"重建后重跑迁移 |
| 日志里中文在某些终端是乱码 | 终端编码问题，不影响功能；自检脚本已强制 UTF-8 输出 |
| 提示"暂无表结构知识库" | 知识库没导入。让 Lead 导入 `seed/knowledge-v1.sql`，或先在管理端同步字典 |
| 提问后 SQL 能生成但试跑报错 | 常见于字段/关联写错，系统会自动修复 2 次；仍失败看 `execError`（MySQL 原始报错） |
| `unsupported format character 'Y'` | M2 已修复（PyMySQL 把 SQL 里的 `%Y%m` 当 Python 格式化符），见 `exec_verifier._fetch` |
| 管理端过滤参数没生效 | 参数名用小驼峰：`tableName` / `reviewStatus` / `execStatus` / `commonOnly` |
| 演示前想清历史 | `uv run python -m app.tools.reset_demo_data --yes`（只清会话/消息/LLM 日志，知识库不动） |

---

## 8. 下一步（M4）

M4 的后端能力大部分已在 M3 一起完成：管理端统计 `/stats`、`MANUAL` 手动验证、提示词查看/编辑、
试跑档位开关、离线评测 `eval_run`、前台字典接口。

剩余主要工作：与前端联调修补、按验收反馈调整提示词/知识库、跑评测回归并整理 `docs/07-评测报告.md`。
若评测需要新增落表（例如 `t_eval_run` 记录每次评测便于对比），**先与 Lead 确认并同步更新 `docs/08`**，不要擅自改 DDL。
