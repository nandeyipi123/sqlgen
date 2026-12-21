# SQLGen · 电力营销「问答式 SQL 生成」

> **用一句中文描述你要什么数据，系统给你一条结构已校验的 SQL。**

面向部门售后运维人员：不执行业务库查询、不碰写权限——**只生成经过表结构（`EXPLAIN`）校验的 SQL，一键格式化复制后在 Navicat 中执行**。

```
你：「请查询组织编号为 5100150 下所有用户的欠费清单，包括列：供电单位、用户编号、用户名称、欠费年月、欠费值」
                    ↓
┌──────────────────────────────────────────┐
│ 结构已校验 · 耗时 2.8s        🔵 结构已校验│
│ SELECT o.name AS 供电单位, ...            │
│      org_no LIKE '5100150%'              │
│ 我是怎么理解的：欠费=应收-实收, 现表∪归档  │
└──────────────────────────────────────────┘
```

> 营销库（`epmp`）首轮提问按「**组织编号 + 需要的列**」标准格式（对话页提供「填入标准模板」按钮）；后续支持在同一会话中直接多轮追问（如「加一列用户状态」「只看 202601」）。
> 编号、代码值、字段中文名分别在前台顶部「组织速查 / 枚举速查 / 字段速查」查询。

---

## 当前状态（2026-12）

| 指标 / 维度 | 当前状态 |
|---|---|
| 默认知识库 | 营销库 `epmp`（251 张表 / 100 张核心池表 / 6,177 个已清洗字段 / 48 条启用口径 / 113 条启用范例） |
| 28 题独立盲测 | **96.4%（27/28 一次通过，0 次修复；对齐投运日期口径后实效 28/28）** |
| 防错与闭环 | 案例列清单贪心覆盖 + 缺列定向反查 + JOIN 关系图谱 + 条件触发 `PLAN_TABLES` + `sqlglot` AST 守卫 + `EXPLAIN` 结构校验 + 错题标记审查闭环 |
| 技术栈 | Vue 3 + Element Plus + Pinia + Vite / FastAPI (Python 3.12) + SQLAlchemy 2 + sqlglot / MySQL 8 / DeepSeek API / Docker Compose + Caddy |

---

## 快速开始（本地开发）

### 前置依赖

| 依赖 | 版本 | 说明 |
|---|---|---|
| Python | 3.12 | 用 `uv` 管理，见 `server/pyproject.toml` |
| Node.js | 20+ | 前端构建 |
| MySQL | 8.0+ | 本项目便携版脚本见 `scripts/start-mysql.ps1` |
| DeepSeek API Key | — | 配在 `server/.env` 的 `DEEPSEEK_API_KEY` |

### 启动步骤

```powershell
# 0) 启动本地便携 MySQL
.\scripts\start-mysql.ps1

# 1) 启动后端
cd server
uv sync
copy .env.example .env      # 填入 DEEPSEEK_API_KEY 与数据库连接
uv run alembic upgrade head # 建表 + 初始化
uv run uvicorn app.main:app --reload --port 8080
#   接口文档：http://127.0.0.1:8080/docs

# 2) 启动前端
cd web
npm install
npm run dev
#   打开 http://127.0.0.1:5173
```

### 环境自检与测试

```powershell
# 环境自检
.\scripts\check-env.ps1

# 后端单元测试
cd server
$env:PYTHONPATH='.'
uv run pytest

# 前端类型检查与子路径构建
cd web
npm run type-check
npm run build:subpath
```

---

## 架构概览

```
Vue3 前端  ──SSE──►  FastAPI 编排器
                        │
        ┌───────────────┼────────────────┐
        ▼               ▼                ▼
   5 层匹配引擎    sqlglot 硬校验     只读 EXPLAIN 校验
 (口径/范例/图谱)        │                │
        └────► DeepSeek 生成 ◄──── 报错回灌修复 ┘
                        │
                落库 + SSE 返回 + 问题审查闭环
```

详细匹配机制见 [21-多轮追问与5层匹配规则](docs/21-多轮追问与5层匹配规则.md)。

---

## 目录结构

```
sqlgen/
├─ docs/            # 14 份现行核心文档（需求 / 架构 / 契约 / 匹配规则 / 部署 / 盲测报告）
├─ server/          # FastAPI 后端（app/{api,services,models,core,data,tools}, alembic, tests）
├─ web/             # Vue 3 前端（src/{views,components,layouts,api,stores,utils}）
├─ deploy/          # Docker Compose、Dockerfile.api、Caddy 配置与打包部署脚本
├─ seed/            # 提示词种子、epmp JOIN 图谱、基线范例与盲测评测集
├─ import/          # epmp_keys.json（JOIN 图谱构建单测依赖的键索引元数据）
├─ scripts/         # 本地便携 MySQL 启停与环境自检脚本
└─ README.md
```

---

## 核心文档

| 文档 | 面向角色 | 内容 |
|---|---|---|
| [12-使用手册](docs/12-使用手册.md) | 使用人 | 提问规范、结果解读、能力边界与排查方式 |
| [01-需求规格说明书](docs/01-需求规格说明书.md) | 产品 / 决策 | 业务背景、功能清单与验收标准 |
| [02-技术架构设计](docs/02-技术架构设计.md) | 开发者 | 技术选型、流水线设计与安全机制 |
| [03-知识库与提示词规范](docs/03-知识库与提示词规范.md) | 维护者 | Schema 注入格式与提示词调优规范 |
| [04-接口契约](docs/04-接口契约.md) | 前后端 | REST 接口、SSE 协议与错误码约定 |
| [08-数据库DDL.sql](docs/08-数据库DDL.sql) | 开发者 | 平台元数据表 DDL 定义 |
| [20-生成SQL流程与AI输入说明书](docs/20-生成SQL流程与AI输入说明书.md) | 开发者 | 完整生成链路与 LLM 输入构造 |
| [21-多轮追问与5层匹配规则](docs/21-多轮追问与5层匹配规则.md) | 开发者 / 维护者 | 首轮/追问改写及 5 层匹配引擎速览 |
| [22-知识库维护流程](docs/22-知识库维护流程.md) | 管理员 | 表池、字段中文名、口径与范例维护 SOP |
| [23-部署方案](docs/23-部署方案.md) | 运维 | Docker Compose + Caddy 子路径发布、备份与回滚 |
| [24-案例驱动生成](docs/24-案例驱动生成.md) | 开发者 | 列清单覆盖与引用列闭包裁剪设计 |
| [25-生成准确率优化方案](docs/25-生成准确率优化方案.md) | 开发者 | 准确率系统性优化方案（M33） |
| [27-epmp盲测评测报告](docs/27-epmp盲测评测报告.md) | 验收 | 最新 28 题盲测结果与分项统计 |
| [30-epmp全量251表中文名清洗审核报告](docs/30-epmp全量251表中文名清洗审核报告.md) | 维护者 | 全量 251 表 / 6,177 字段中文名清洗审计总结 |
