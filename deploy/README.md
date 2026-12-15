# SQLGen 部署手册（阿里云 8.137.194.102 · Caddy + Docker）

> 目标：把电力营销「问答式 SQL 生成」系统部署到甲方阿里云服务器，
> **绝不影响**服务器上正在运行的 `inaswmp.cn` 站点（Caddy + `/srv/yshome` + `yshome.service`）。
>
> **当前状态（2026-11-23 12:52）：Phase 1 + Phase 2 已完成并验证，访问地址 <https://inaswmp.cn/sqlgen/>**
> （Caddy 子路径已上线，SSE 实测逐条到达；默认密码按甲方要求暂未修改，见 §8 安全提醒）

---

## 0. 服务器事实（2026-11-23 只读探测，部署前请再跑一次 preflight 确认没变）

| 项 | 现状 |
|---|---|
| 主机 | 8.137.194.102，Ubuntu 22.04.5，2C / 1736MB RAM / 4GB swap / 40G 盘（剩 26G） |
| 现有项目 | **Caddy 2.11.7 占 80/443**，站点 `inaswmp.cn`（HTTPS 证书已签好） |
| 现有后端 | systemd `yshome.service`：FastAPI `127.0.0.1:8000`（勿动） |
| 现有静态 | `root /srv/yshome/web/dist`（勿动） |
| 现有数据库 | **无 MySQL**（本项目自带 mysql 容器，不冲突） |
| Docker | Phase 1 安装：docker.io 29.1.3 + docker-compose-v2 2.40.3 |
| UFW | 22/8080/80/443 已放行；**本项目不需要新开端口**（8088 只绑 127.0.0.1） |
| Python | 系统 3.10（api 跑在 python:3.12-slim 容器里，不依赖宿主） |

### 本方案的隔离设计（一句话）

> 独立目录 `/opt/sqlgen`、独立 compose project `sqlgen`、容器名 `sqlgen-*`、
> 独立 mysql 容器（不发布 3306）、api 只绑 `127.0.0.1:8088`、
> 只**追加** Caddy 里 `/sqlgen/*` 两段 handle，**绝不修改**现有站点块 / `/srv/yshome` / `yshome.service` / UFW。

```
浏览器
  │  https://inaswmp.cn/sqlgen/            （复用现有证书，无需新域名）
  ▼
Caddy（宿主，现有，80/443）
  ├─ /sqlgen/api/*  → uri strip_prefix /sqlgen → reverse_proxy 127.0.0.1:8088  （SSE: flush_interval -1）
  ├─ /sqlgen/*      → uri strip_prefix /sqlgen → root /opt/sqlgen/web/dist（try_files → index.html）
  └─ 现有 /api/* /media/* / catch-all       → 127.0.0.1:8000 / /srv/yshome/web/dist （原样不动）
  ▼
sqlgen-api 容器（python:3.12，uvicorn 8000，只绑回环 127.0.0.1:8088 → 宿主）
  ▼
sqlgen-mysql 容器（mysql:8.0，utf8mb4，仅内网，数据 /opt/sqlgen/mysql-data）
```

**Phase 1（不需要 DNS、不碰 Caddy，可独立完成）**：装 Docker → 建目录 → 传代码/静态/dump →
起 mysql → 导入三库 → 建账号/改数据源主机 → 清空聊天记录 → 起 api → 本机 health 验证 → 备份 cron。
**Phase 2（等 Lead 通知）**：前端子路径版 `dist` 就绪 → 上传 → 在 Caddy 现有站点块最前面加两段 `handle`
→ 备份 → `caddy validate` → `caddy reload` → 内网/外网验收。

---

## 1. 本地准备（Windows 开发机）

```powershell
# 0) 位于项目根：D:\临时文件夹\sqlgen
# 1) 导出三库 dump（只读，不影响本地 8080/5173 正在跑的服务）
pwsh -File deploy\scripts\export-local-db.ps1
#   → deploy\dist\dumps\{sqlgen,epmp_mock,demo_marketing}.sql + sha256sum.txt + local-counts.txt

# 2) 打部署包（默认沿用现有 web/dist；Phase 2 前端子路径版就绪后加 -RebuildWeb）
pwsh -File deploy\scripts\package.ps1 -Version 20261123
#   → deploy\dist\sqlgen-release-20261123.tar.gz
```

> ⚠️ 部署包/`dump` 里**不能有** `server/.env`、密钥、聊天记录以外的隐私数据。
> `package.ps1` 最后有自检；`export-local-db.ps1` 只读本地库。

上传（密码认证；密码只放在执行时的环境变量/输入里，别写进任何文件）：

```powershell
scp deploy\dist\sqlgen-release-20261123.tar.gz root@8.137.194.102:/opt/sqlgen/uploads/
scp deploy\dist\dumps\sqlgen.sql deploy\dist\dumps\epmp_mock.sql deploy\dist\dumps\demo_marketing.sql root@8.137.194.102:/opt/sqlgen/uploads/
scp deploy\dist\dumps\local-counts.txt deploy\dist\dumps\sha256sum.txt root@8.137.194.102:/opt/sqlgen/uploads/
```

---

## 2. Phase 1：服务器上从零到 api 跑通

> 以下命令都在服务器 root 下执行。所有步骤**先 dry-run 看命令，再加 `--apply`**。

### 2.1 只读探测（每次动手前先跑）

```bash
bash /opt/sqlgen/scripts/preflight.sh
# 输出：现有 Caddy/站点/端口/服务/数据库/磁盘/cron 现状 + 可安全使用的端口/目录/容器名建议
```

### 2.2 安装 Docker（只装两个包，不 upgrade、不重启服务器）

```bash
bash /opt/sqlgen/scripts/deploy.sh install-docker          # 先看命令
bash /opt/sqlgen/scripts/deploy.sh install-docker --apply  # 真正执行
# 内容：apt-get install -y docker.io docker-compose-v2
#       systemctl enable --now docker
#       写 /etc/docker/daemon.json（国内镜像加速；已存在则先备份）
#       验证 docker version / docker compose version
```

> 实测：Docker Hub 直连超时，已配置镜像加速
> `docker.1panel.live / docker.m.daocloud.io / docker.1ms.run / docker.xuanyuan.me`。

### 2.3 准备 `.env`（密钥只在服务器上写，chmod 600）

```bash
# 解包（脚本会自动解到 staging 并安装；如手动安装可用下面命令）
tar -xzf /opt/sqlgen/uploads/sqlgen-release-20261123.tar.gz -C /opt/sqlgen/uploads/

cp /opt/sqlgen/uploads/sqlgen-release-20261123/.env.example /opt/sqlgen/.env
chmod 600 /opt/sqlgen/.env
vi /opt/sqlgen/.env
```

必填/注意项（详见文件内注释）：

| 变量 | 说明 |
|---|---|
| `DB_ROOT_PASSWORD` | 随机强密码（只用于初始化/备份/恢复） |
| `DB_APP_PASSWORD` | 随机（平台库账号，compose 自动拼连接串） |
| `DB_RO_PASSWORD` | **沿用本地 `sqlgen_ro_2026`**（`t_datasource` 里存的就是它） |
| `DB_EPMP_PASSWORD` | **沿用本地 `epmp_ro_2026`**（Fernet 密文，改了就解不开） |
| `DB_STRUCT_PASSWORD` | 随机（结构库 DDL 导入账号） |
| `DEEPSEEK_API_KEY` | 甲方 Key（写入服务器，不进仓库） |
| `APP_SECRET_KEY` | **原样复制本地 `server/.env` 的值**（否则数据源密码解不开） |
| `LLM_MODEL` | `deepseek-flash`（甲方指定；实际返回模型见 `t_llm_call_log.model`） |
| `SQLGEN_API_PORT` | 默认 8088（只绑 127.0.0.1，不用开 UFW） |

### 2.4 首次部署（一条命令跑完：建目录→装包→建镜像→起 mysql→导入三库→修数据源→清聊天→起 api→健康检查）

```bash
bash /opt/sqlgen/scripts/deploy.sh first-deploy \
  --package /opt/sqlgen/uploads/sqlgen-release-20261123.tar.gz \
  --platform-dump /opt/sqlgen/uploads/sqlgen.sql \
  --struct-dump /opt/sqlgen/uploads/epmp_mock.sql \
  --demo-dump /opt/sqlgen/uploads/demo_marketing.sql \
  --reset-chat          # 甲方选「知识库+配置迁移，聊天记录清空」
# 先不加 --apply 看一遍命令；确认无误后追加 --apply
```

脚本里会做（与手工步骤一一对应）：

1. `mkdir -p /opt/sqlgen/{mysql-data,mysql-init,api-build,web,backups,logs,uploads,scripts}`
2. 解包 → 安装 `docker-compose.yml`、`api-build/`（Dockerfile+server 代码）、`scripts/`、`mysql-init/`
3. `docker compose build api`（镜像 `sqlgen-api:20261123`，国内 PyPI 镜像）
4. `docker compose up -d mysql` → 首次自动执行 `mysql-init/01-init.sh`
   建库 `sqlgen/epmp_mock/demo_marketing` + 账号 `sqlgen_app / sqlgen_ro / epmp_ro / sqlgen_struct`
5. 导入 dump（顺序：平台库 → Alembic 补齐 → 结构库 → 演示库）
6. `UPDATE t_datasource SET jdbc_url = REPLACE(...,'127.0.0.1','mysql')`（容器内网主机名）
7. 默认知识库切到营销库（ds_id=2）
8. `TRUNCATE t_chat_message / t_chat_session / t_llm_call_log`（聊天记录清空）
9. `docker compose up -d api`（只绑 `127.0.0.1:8088`）
10. `curl http://127.0.0.1:8088/api/health` 验证

### 2.5 验收（Phase 1 必做，证据贴报告）

```bash
bash /opt/sqlgen/scripts/deploy.sh status     # docker ps / stats / 端口 / 现有站点 200
bash /opt/sqlgen/scripts/deploy.sh health     # api health + 登录接口
bash /opt/sqlgen/scripts/deploy.sh verify     # 逐项行数/字符集/数据源/聊天记录=0
```

**期望数字**（本地 2026-11-23 实测）：

| 项 | 期望 | 说明 |
|---|---|---|
| `epmp_mock` 表/字段 | **251 / 6177** | 结构库，无数据 |
| `t_table_dict` | **260** | = 营销库 ds2 251 + 示例库 ds1 9 |
| `t_column_dict` | **6234** | = ds2 6177 + ds1 57 |
| `t_sql_example` | **70** | ds1 20 + ds2 50 |
| `t_org_dict` | **340** | 营销组织字典 |
| `t_glossary` | 62 | ds1 17 + ds2 45 |
| `t_code_dict` | 2243 | 权威枚举 |
| `t_prompt_template` | 5 | GENERATE/REPAIR/COLUMN_NAMING/ENUM_LABELING/EXAMPLE_DESCRIBE |
| `t_datasource` | 2 | 迁移后 jdbc_url 主机必须是 `mysql` |
| `t_chat_message/session/llm_call_log` | **0 / 0 / 0** | 甲方要求清空 |
| 字符集 | utf8mb4 / utf8mb4_0900_ai_ci | 三库都要 |

> 若期望数字与实际不一致：先看 `local-counts.txt`（本地导出时的快照）逐项核对，
> 把差异贴进报告再决定，不要直接删数据。

### 2.6 备份 cron（每天 03:10，保留 7 天）

```bash
bash /opt/sqlgen/scripts/backup.sh                       # dry-run 看备份内容
bash /opt/sqlgen/scripts/backup.sh --install-cron --apply
# 生成 /etc/cron.d/sqlgen（新文件；先 ls /etc/cron.d 确认不和现有文件冲突）
# 内容：10 3 * * * root /bin/bash /opt/sqlgen/scripts/backup.sh --apply >> /opt/sqlgen/logs/backup.log 2>&1
```

---

## 3. Phase 2：Caddy 子路径接入（等 Lead 通知，DNS 不需要）

前提：**前端子路径版 `web/dist` 已就绪并上传**（Lead 会通知；本阶段之前不要覆盖 `/opt/sqlgen/web/dist`）。

1. 上传新 `dist` 并切到版本目录：

```bash
mkdir -p /opt/sqlgen/web/releases/20261124
tar -xzf /opt/sqlgen/uploads/web-dist-sqlgen-subpath.tar.gz -C /opt/sqlgen/web/releases/20261124
ln -sfn /opt/sqlgen/web/releases/20261124/dist /opt/sqlgen/web/dist
chmod -R a+rX /opt/sqlgen/web/releases/20261124/dist
chmod a+x /opt/sqlgen /opt/sqlgen/web
```

2. 先备份，再在**现有 `inaswmp.cn { ... }` 站点块最前面**插入 `deploy/caddy-sqlgen.caddyfile`
   里的内容：`redir /sqlgen /sqlgen/ 308`（防不带斜杠落到 yshome catch-all）+ 两段 `handle`
   （`/sqlgen/api/*` 必须在 `/sqlgen/*` 之前，顺序不能反）。
   **不新增 site block，不改现有 `/api/*`、`/media/*`、catch-all。**

3. 校验 + 热加载（不中断现有站点）：

```bash
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak.$(date +%F-%H%M%S)
caddy validate --config /etc/caddy/Caddyfile
caddy reload --config /etc/caddy/Caddyfile
```

4. 验收：

```bash
# 服务器本机
curl -k --resolve inaswmp.cn:443:127.0.0.1 https://inaswmp.cn/sqlgen/            # 返回 index.html
curl -k --resolve inaswmp.cn:443:127.0.0.1 https://inaswmp.cn/sqlgen/api/health  # {"code":0,...}
curl -k --resolve inaswmp.cn:443:127.0.0.1 https://inaswmp.cn/api/…              # 现有接口行为不变
# 外网
curl -I https://inaswmp.cn/sqlgen/        # 200
curl -I https://inaswmp.cn/               # 现有站点仍 200

# SSE 验证：浏览器打开 /sqlgen/ 提问，阶段进度应逐条出现（不能卡在"匹配表结构"）
```

5. 回滚 Caddy：

```bash
cp /etc/caddy/Caddyfile.bak.<时间戳> /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile && caddy reload --config /etc/caddy/Caddyfile
```

---

## 4. 更新发布（不改 MySQL 数据）

```powershell
# 本地
pwsh -File deploy\scripts\package.ps1 -Version 20261201
scp deploy\dist\sqlgen-release-20261201.tar.gz root@8.137.194.102:/opt/sqlgen/uploads/
```

```bash
# 服务器（先 dry-run，再 --apply）
bash /opt/sqlgen/scripts/deploy.sh update --package /opt/sqlgen/uploads/sqlgen-release-20261201.tar.gz --apply
# 自动：备份旧 compose/api-build → 装新包 → 重建镜像 → alembic upgrade head → 重启 api → 健康检查
# 前端 dist 更新：上传后切 /opt/sqlgen/web/dist 软链（Caddy 静态文件，无需 reload）
```

### 4.1 二次发布（只改后端代码，最小流程）

> 适用于「后端缺陷修复、前端 dist 不变、数据库结构不变」的发布。
> 例：2026-11-23 修复模型输出截断（max_tokens 8192 + 格式修复重试）。

```powershell
# ① 本地：只打 api 包（-SkipWeb，不动 web/dist）
pwsh -File deploy\scripts\package.ps1 -Version 20261123b -SkipWeb
# ② 上传
scp deploy\dist\sqlgen-release-20261123b.tar.gz root@8.137.194.102:/opt/sqlgen/uploads/
```

```bash
# ③ 服务器：先备份（DB + .env + compose + 当前镜像 tag）
bash /opt/sqlgen/scripts/backup.sh --apply
# ④ 发布（先 dry-run 看命令，再加 --apply）
bash /opt/sqlgen/scripts/deploy.sh update \
  --package /opt/sqlgen/uploads/sqlgen-release-20261123b.tar.gz
bash /opt/sqlgen/scripts/deploy.sh update \
  --package /opt/sqlgen/uploads/sqlgen-release-20261123b.tar.gz --apply
# 自动：备份旧 api-build/compose → 构建 sqlgen-api:20261123b → alembic（无结构变更时 no-op）
#       → up -d api（mysql 不动、数据不动）→ health 检查 → 把 .env 的 SQLGEN_VERSION 写成新版本
# ⑤ 发布后确认
docker compose -f /opt/sqlgen/docker-compose.yml --project-name sqlgen --env-file /opt/sqlgen/.env ps
docker inspect -f '{{.Config.Image}}' sqlgen-api
curl -sS http://127.0.0.1:8088/api/health
curl -sS https://inaswmp.cn/sqlgen/api/health
ss -tlnp | grep -E ':(8088|3306)\b'   # 不应出现新端口
```

回滚（旧镜像仍保留）：

```bash
bash /opt/sqlgen/scripts/deploy.sh rollback --to 20261123 --apply
# Caddy 本次发布不涉及，无需动 /etc/caddy/Caddyfile
```
## 5. 回滚

```bash
# 看可用版本
ls -1dt /opt/sqlgen/web/releases/*/ | head
docker images | grep sqlgen-api

# 回滚 api + 静态到旧版本（数据库不动）
bash /opt/sqlgen/scripts/deploy.sh rollback --to 20261123 --apply

# 连数据库一起回滚
bash /opt/sqlgen/scripts/deploy.sh rollback --to 20261123 \
  --restore-db /opt/sqlgen/backups/2026-11-23-031000 --apply
```

## 6. 备份 / 恢复

```bash
bash /opt/sqlgen/scripts/backup.sh                                  # dry-run
bash /opt/sqlgen/scripts/backup.sh --apply                          # 立即备份
ls -la /opt/sqlgen/backups/                                         # 每次一个时间戳目录
bash /opt/sqlgen/scripts/backup.sh --restore /opt/sqlgen/backups/<时间戳> --apply   # 恢复（需输 YES）
```

每次备份内容：`sqlgen-platform.sql.gz`（最重要）、`epmp_mock-schema.sql.gz`、
`demo_marketing.sql.gz`、`web-dist.tar.gz`、`docker-compose.yml`、`dot-env.bak`（chmod 600）、
`docker-images.txt`、`version.txt`、`sha256sum.txt`；自动清理 7 天前备份。

## 7. 日志 / 排障

```bash
bash /opt/sqlgen/scripts/deploy.sh logs api      # docker logs 跟随
bash /opt/sqlgen/scripts/deploy.sh logs mysql
docker stats --no-stream                          # 内存占用（1.7G 机器要盯住）
cat /opt/sqlgen/logs/backup.log                   # 每日备份日志
journalctl -u caddy -n 100                        # 现有 Caddy 日志（只读）
mysql -h127.0.0.1 -P3306 -u... 2>/dev/null || echo "mysql 只在容器内网，用 docker compose exec mysql"
```

| 现象 | 排查 |
|---|---|
| `/sqlgen/api/health` 502 | `docker compose ps` 看 api 是否 healthy；`logs api` 看连库错误 |
| 页面能开但接口 404 | Caddy 两段 `handle` 顺序/`strip_prefix` 写错，或 api 容器未起 |
| SSE 卡在"匹配系统结构" | Caddy 的 `reverse_proxy` 少了 `flush_interval -1` |
| 试跑永远失败/连不上库 | `t_datasource.jdbc_url` 主机没改成 `mysql`；或 `APP_SECRET_KEY` 与本地不一致 |
| 登录后提问报"未配置大模型" | `.env` 的 `DEEPSEEK_API_KEY` 为空/占位符；改完 `docker compose up -d api` 重启 |
| 内存紧张/服务器变慢 | `docker stats`；mysql 已限 700m、api 限 400m，仍紧张可调 compose `mem_limit` |
| 提问报「模型输出格式不合法」 | 先按前端【提问模板】的「组织编号 + 包括：列清单」格式重写问题；非标准措辞会降低稳定性（实测标准格式连续成功，非标准措辞偶发失败） |

## 8. 安全提醒（本轮甲方要求先保持默认密码）

- 🔴 **公网可访问 + 默认密码**：前台 `sqlgen@2026` / 管理员 `admin@2026` 目前未改。
  任何知道地址的人都能登录并消耗 DeepSeek 额度（日预算 200 万 tokens 兜底，但不是零成本）。
  **建议上线后尽快改密码**：见 `docs/23-部署方案.md` §安全清单（后台改 / SQL 写 bcrypt 哈希两条路径）。
- `.env` 权限 600，只 root 可读；备份里的 `dot-env.bak` 同样敏感。
- MySQL 不发布宿主端口；api 只绑回环；只有 Caddy 暴露 443。
- 阿里云安全组/UFW 保持现状，不新增端口。

## 9. 文件清单

```
deploy/
├─ README.md                     # 本文件：从零到上线 runbook
├─ docker-compose.yml            # mysql + api（无 web 容器；Caddy 托管静态）
├─ Dockerfile.api                # api 镜像（python:3.12-slim + uv.lock）
├─ .env.example                  # 生产变量模板（无真实密钥）
├─ caddy-sqlgen.caddyfile        # Phase 2 子路径 Caddy 片段（不应用）
├─ mysql-init/01-init.sh         # 首次建库+建账号（密码从 env 注入）
├─ systemd/sqlgen.service        # 可选开机自启（冗余保险）
└─ scripts/
   ├─ preflight.sh               # 只读探测（不改任何配置）
   ├─ deploy.sh                  # 首部署/更新/回滚/状态/健康/校验（默认 dry-run）
   ├─ backup.sh                  # 备份/恢复/cron（默认 dry-run）
   ├─ verify-migration.sql       # 迁移校验 SQL
   ├─ package.ps1                # 本地打部署包
   └─ export-local-db.ps1        # 本地导出三库 dump
```

设计说明、冲突矩阵、数据迁移与回滚细节见 [`docs/23-部署方案.md`](../docs/23-部署方案.md)。
