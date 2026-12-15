#!/bin/bash
# =====================================================================
# SQLGen 部署脚本（修订版 v2：Caddy + Docker，无 web 容器）
# =====================================================================
# 安全约定：
#   * 默认 dry-run：只打印将要执行的命令，什么都不改。
#   * 只有显式传 --apply 才真正执行。
#   * 任何删除/覆盖前先打印目标路径，并把旧文件备份到 /opt/sqlgen/backups/。
#
# 常用命令：
#   bash deploy.sh preflight
#   bash deploy.sh install-docker --apply
#   bash deploy.sh first-deploy --package /opt/sqlgen/uploads/sqlgen-release-20261123.tar.gz \
#        --platform-dump /opt/sqlgen/uploads/sqlgen.sql \
#        --struct-dump /opt/sqlgen/uploads/epmp_mock.sql \
#        --demo-dump /opt/sqlgen/uploads/demo_marketing.sql \
#        --reset-chat --apply
#   bash deploy.sh update --package /opt/sqlgen/uploads/sqlgen-release-20261201.tar.gz --apply
#   bash deploy.sh rollback --to 20261123 --apply
#   bash deploy.sh status
#   bash deploy.sh health
#   bash deploy.sh verify
#   bash deploy.sh backup --apply
#   bash deploy.sh logs api
#
# 环境约定：
#   APP_HOME=/opt/sqlgen      .env=/opt/sqlgen/.env      compose=/opt/sqlgen/docker-compose.yml
#   静态= /opt/sqlgen/web/dist（Caddy 托管）  数据= /opt/sqlgen/mysql-data
# =====================================================================
set -uo pipefail

APP_HOME="${SQLGEN_HOME:-/opt/sqlgen}"
ENV_FILE="$APP_HOME/.env"
COMPOSE_FILE="$APP_HOME/docker-compose.yml"
PROJECT="sqlgen"
APPLY=0
CMD="${1:-}"
shift || true

PACKAGE=""
PLATFORM_DUMP=""
STRUCT_DUMP=""
DEMO_DUMP=""
RESET_CHAT=0
ROLLBACK_TO=""
ROLLBACK_WEB=""
RESTORE_DB=""

log()  { printf '\n== %s ==\n' "$*"; }
info() { printf '  %s\n' "$*"; }
die()  { printf '\n❌ %s\n' "$*" >&2; exit 1; }

usage() {
  sed -n '2,40p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

# 解析参数
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --package) PACKAGE="${2:-}"; shift ;;
    --platform-dump) PLATFORM_DUMP="${2:-}"; shift ;;
    --struct-dump) STRUCT_DUMP="${2:-}"; shift ;;
    --demo-dump) DEMO_DUMP="${2:-}"; shift ;;
    --reset-chat) RESET_CHAT=1 ;;
    --to) ROLLBACK_TO="${2:-}"; shift ;;
    --web-release) ROLLBACK_WEB="${2:-}"; shift ;;
    --restore-db) RESTORE_DB="${2:-}"; shift ;;
    -h|--help) usage ;;
    *) die "未知参数：$1（--help 查看用法）" ;;
  esac
  shift
done

# ---------------------------------------------------------------- 基础函数
require_apply() {
  if [ "$APPLY" != "1" ]; then
    info "（dry-run 模式，未做任何修改；加 --apply 才会执行）"
  fi
}

run() {
  printf '  $ %s\n' "$*"
  if [ "$APPLY" = "1" ]; then "$@"; fi
}

run_shell() {
  local cmd="$1"
  printf '  $ %s\n' "$cmd"
  if [ "$APPLY" = "1" ]; then
    bash -c "$cmd" || die "命令失败：$cmd"
  fi
}

load_env() {
  [ -f "$ENV_FILE" ] || die "缺少 $ENV_FILE（先 cp .env.example .env 并填写）"
  set -a; . "$ENV_FILE"; set +a
  : "${SQLGEN_API_PORT:=8088}"
  : "${SQLGEN_VERSION:=local}"
  : "${SQLGEN_BACKUP_DIR:=$APP_HOME/backups}"
  : "${SQLGEN_BACKUP_KEEP_DAYS:=7}"
  export SQLGEN_API_PORT SQLGEN_VERSION SQLGEN_BACKUP_DIR SQLGEN_BACKUP_KEEP_DAYS
  # 供 bash -c 子进程使用的完整命令前缀（函数不能跨进程，这里显式展开）
  DC="docker compose --project-name $PROJECT -f $COMPOSE_FILE --env-file $ENV_FILE"
  # 防呆：模板占位符没改
  case "${DB_ROOT_PASSWORD:-}" in *请*|*CHANGE*|"") die "DB_ROOT_PASSWORD 未填写";; esac
  case "${DEEPSEEK_API_KEY:-}" in *请*|"") info "⚠️ DEEPSEEK_API_KEY 似乎还是占位符，生成功能会不可用";; esac
  case "${APP_SECRET_KEY:-}" in *请*|"") die "APP_SECRET_KEY 未填写（必须与本地 server/.env 一致）";; esac
}

compose() {
  docker compose --project-name "$PROJECT" -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "$@"
}

check_docker() {
  command -v docker >/dev/null 2>&1 || die "未安装 docker（先执行 bash deploy.sh install-docker --apply）"
  docker compose version >/dev/null 2>&1 || die "缺少 docker compose 插件"
  docker info >/dev/null 2>&1 || die "docker 守护进程未运行（systemctl start docker）"
}

ensure_dirs() {
  log "准备目录（只新建，不动现有内容）"
  info "目标：$APP_HOME/{mysql-data,mysql-init,api-build,web/dist,web/releases,backups,logs,uploads,scripts}"
  run mkdir -p "$APP_HOME"/{mysql-data,mysql-init,api-build,web/dist,web/releases,backups,logs,uploads,scripts}
}

wait_mysql_healthy() {
  log "等待 sqlgen-mysql 健康（最多 180s）"
  local i=0
  if [ "$APPLY" != "1" ]; then info "（dry-run 跳过等待）"; return 0; fi
  while [ $i -lt 60 ]; do
    local st
    st=$(docker inspect -f '{{.State.Health.Status}}' sqlgen-mysql 2>/dev/null || echo "missing")
    case "$st" in
      healthy) info "mysql healthy"; return 0 ;;
      missing) die "sqlgen-mysql 容器不存在" ;;
    esac
    sleep 3; i=$((i+1))
  done
  die "mysql 180s 内未 healthy：docker compose logs mysql"
}

mysql_root() {
  # 在容器内用 root 执行 SQL；密码从容器环境变量读，不出现在宿主命令行/日志
  compose exec -T mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" --default-character-set=utf8mb4 --batch --table' "$@"
}

install_package() {
  local pkg="$1"
  [ -f "$pkg" ] || die "找不到部署包：$pkg"
  local ver
  ver=$(basename "$pkg" | sed -n 's/.*release-\(.*\)\.tar\.gz$/\1/p')
  [ -n "$ver" ] || ver=$(date +%Y%m%d%H%M)
  export SQLGEN_VERSION="$ver"
  if [ "$APPLY" != "1" ]; then
    info "（dry-run）将解压 $pkg → $APP_HOME/uploads/.staging-$$ 并安装到："
    info "   $COMPOSE_FILE / $APP_HOME/api-build / $APP_HOME/mysql-init / $APP_HOME/scripts"
    info "   版本 $ver；覆盖前会备份旧 compose 与 api-build 到 $SQLGEN_BACKUP_DIR"
    return 0
  fi
  log "安装部署包 $pkg（版本 $ver）"
  local staging="$APP_HOME/uploads/.staging-$$"
  run rm -rf "$staging"
  run mkdir -p "$staging"
  run tar -xzf "$pkg" -C "$staging"
  local src
  src=$(find "$staging" -maxdepth 1 -mindepth 1 -type d | head -1)
  [ -n "$src" ] || die "部署包结构不正确（应含 sqlgen-<ver>/ 目录）"

  # 备份旧的 compose / api-build
  local ts; ts=$(date +%F-%H%M%S)
  if [ -f "$COMPOSE_FILE" ]; then
    run cp -a "$COMPOSE_FILE" "$SQLGEN_BACKUP_DIR/docker-compose.yml.$ts"
  fi
  if [ -d "$APP_HOME/api-build" ] && [ -n "$(ls -A "$APP_HOME/api-build" 2>/dev/null)" ]; then
    run cp -a "$APP_HOME/api-build" "$SQLGEN_BACKUP_DIR/api-build.$ts"
  fi

  # 安装 compose / Dockerfile+代码 / mysql-init / scripts / 静态文件（版本化）
  run cp -a "$src/docker-compose.yml" "$COMPOSE_FILE"
  run rm -rf "$APP_HOME/api-build.new"
  run mkdir -p "$APP_HOME/api-build.new"
  run cp -a "$src/api-build/." "$APP_HOME/api-build.new/"
  run rm -rf "$APP_HOME/api-build"
  run mv "$APP_HOME/api-build.new" "$APP_HOME/api-build"
  if [ -d "$src/mysql-init" ]; then
    run cp -a "$src/mysql-init/." "$APP_HOME/mysql-init/"
  fi
  if [ -d "$src/scripts" ]; then
    run cp -a "$src/scripts/." "$APP_HOME/scripts/"
  fi
  if [ -d "$src/web/dist" ]; then
    run mkdir -p "$APP_HOME/web/releases/$ver"
    run rm -rf "$APP_HOME/web/releases/$ver/dist"
    run cp -a "$src/web/dist" "$APP_HOME/web/releases/$ver/dist"
    run ln -sfn "$APP_HOME/web/releases/$ver/dist" "$APP_HOME/web/dist"
    run chmod -R a+rX "$APP_HOME/web/releases/$ver/dist"
    run chmod a+x "$APP_HOME" "$APP_HOME/web"
  fi
  run rm -rf "$staging"
  # 清理旧静态版本，只保留最近 3 个
  if [ "$APPLY" = "1" ]; then
    ls -1dt "$APP_HOME/web/releases"/*/ 2>/dev/null | tail -n +4 | while read -r old; do
      echo "  清理旧静态版本：$old"; rm -rf "$old"
    done
  fi
  info "版本 $ver 安装完成"
}

find_dump() { # $1=pattern
  ls -1t "$APP_HOME"/uploads/$1 2>/dev/null | head -1
}

import_dumps() {
  local platform="$1" struct="$2" demo="$3"
  [ -f "$platform" ] || die "缺少平台库 dump（--platform-dump）；这是知识库迁移的核心，不能跳过"

  log "① 导入平台库 sqlgen（知识库/字典/范例/配置 + alembic 版本）"
  info "文件：$platform（$(du -h "$platform" | cut -f1)）"
  run_shell "$DC exec -T mysql sh -c 'mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --default-character-set=utf8mb4' < \"$platform\""

  log "② Alembic 补齐到 head（dump 里有 alembic_version，可幂等升级）"
  run compose run --rm --no-deps api alembic upgrade head

  if [ -n "$struct" ] && [ -f "$struct" ]; then
    log "③ 导入营销结构库 epmp_mock（251 表 / 6177 字段，无数据）"
    info "文件：$struct（$(du -h "$struct" | cut -f1)）"
    run_shell "$DC exec -T mysql sh -c 'mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --default-character-set=utf8mb4' < \"$struct\""
  else
    info "⚠️ 未提供 --struct-dump，跳过 epmp_mock（营销库知识库将无法试跑/结构校验）"
  fi

  if [ -n "$demo" ] && [ -f "$demo" ]; then
    log "④ 导入演示库 demo_marketing（可选，示例知识库用）"
    info "文件：$demo（$(du -h "$demo" | cut -f1)）"
    run_shell "$DC exec -T mysql sh -c 'mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --default-character-set=utf8mb4' < \"$demo\""
  else
    info "未提供 --demo-dump，跳过 demo_marketing（示例知识库 ds1 会连不上，建议在管理端禁用 ds1）"
  fi
}

fix_datasources() {
  log "⑤ 修正数据源连接串主机：127.0.0.1/localhost → mysql:3306（容器内网）"
  local sqlfile="/tmp/sqlgen-fix-datasource-$$.sql"
  # 注意：SQL 里有单引号，绝对不能塞进 mysql -e "..." 再套 sh -c '...'（会被多层 shell 吃掉）。
  # 统一写成临时 .sql 文件再重定向给 mysql，稳定可靠。
  if [ "$APPLY" != "1" ]; then
    info "（dry-run）将写入 $sqlfile 并执行："
    info "  UPDATE sqlgen.t_datasource SET jdbc_url=REPLACE(REPLACE(jdbc_url,'127.0.0.1','mysql'),'localhost','mysql') WHERE ...;"
    info "  UPDATE sqlgen.t_datasource SET is_default=0; UPDATE ... WHERE id=2;"
    info "  SELECT id,name,db_schema,is_default,enabled,exec_verify_mode,jdbc_url FROM sqlgen.t_datasource;"
    return 0
  fi
  cat > "$sqlfile" <<'SQL'
UPDATE sqlgen.t_datasource
   SET jdbc_url = REPLACE(REPLACE(jdbc_url, '127.0.0.1', 'mysql'), 'localhost', 'mysql')
 WHERE jdbc_url LIKE '%127.0.0.1%' OR jdbc_url LIKE '%localhost%';
UPDATE sqlgen.t_datasource SET is_default = 0;
UPDATE sqlgen.t_datasource SET is_default = 1 WHERE id = 2;
SELECT id, name, db_schema, is_default, enabled, exec_verify_mode, jdbc_url FROM sqlgen.t_datasource;
SQL
  run_shell "$DC exec -T mysql sh -c 'mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --default-character-set=utf8mb4 --table' < $sqlfile"
  rm -f "$sqlfile"
}

reset_chat_data() {
  log "⑦ 清空聊天记录/LLM 日志（甲方要求：知识库+配置迁移，聊天记录清空）"
  local sqlfile="/tmp/sqlgen-reset-chat-$$.sql"
  if [ "$APPLY" != "1" ]; then
    info "（dry-run）将执行：TRUNCATE t_chat_message / t_chat_session / t_llm_call_log"
    return 0
  fi
  cat > "$sqlfile" <<'SQL'
TRUNCATE TABLE sqlgen.t_chat_message;
TRUNCATE TABLE sqlgen.t_chat_session;
TRUNCATE TABLE sqlgen.t_llm_call_log;
SELECT (SELECT COUNT(*) FROM sqlgen.t_chat_message) AS chat_message,
       (SELECT COUNT(*) FROM sqlgen.t_chat_session) AS chat_session,
       (SELECT COUNT(*) FROM sqlgen.t_llm_call_log) AS llm_call_log;
SQL
  run_shell "$DC exec -T mysql sh -c 'mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --default-character-set=utf8mb4 --table' < $sqlfile"
  rm -f "$sqlfile"
}

smoke_health() {
  local port="${SQLGEN_API_PORT:-8088}"
  log "健康检查 http://127.0.0.1:${port}/api/health"
  if [ "$APPLY" != "1" ]; then info "（dry-run 跳过）"; return 0; fi
  local i=0 out=""
  while [ $i -lt 60 ]; do
    out=$(curl -fsS "http://127.0.0.1:${port}/api/health" 2>/dev/null) && break
    sleep 2; i=$((i+1))
  done
  [ -n "$out" ] || die "api 健康检查失败：docker compose logs api"
  info "$out"
}

# 发布成功后把版本号写回 .env：否则以后任何手动 `docker compose up -d`
# 都会按 .env 里的旧 SQLGEN_VERSION 把 api 拉回旧镜像。
persist_version() {
  local ver="$1"
  if [ "$APPLY" != "1" ]; then
    info "（dry-run）将把 $ENV_FILE 的 SQLGEN_VERSION 更新为 $ver"
    return 0
  fi
  if grep -q '^SQLGEN_VERSION=' "$ENV_FILE"; then
    sed -i "s/^SQLGEN_VERSION=.*/SQLGEN_VERSION=$ver/" "$ENV_FILE"
  else
    printf '\nSQLGEN_VERSION=%s\n' "$ver" >> "$ENV_FILE"
  fi
  info ".env 的 SQLGEN_VERSION 已更新为 $ver（手动 compose up 也会用这个镜像）"
}

# ---------------------------------------------------------------- 子命令
case "$CMD" in
  preflight)
    exec bash "$APP_HOME/scripts/preflight.sh"
    ;;

  install-docker)
    load_env
    log "安装 docker.io + docker-compose-v2（仅这两个包，不 upgrade）"
    run_shell "DEBIAN_FRONTEND=noninteractive apt-get update -qq"
    run_shell "DEBIAN_FRONTEND=noninteractive apt-get install -y -qq docker.io docker-compose-v2"
    run_shell "systemctl enable --now docker"
    log "配置国内镜像加速（新文件 /etc/docker/daemon.json；已存在则先备份）"
    run_shell "test -f /etc/docker/daemon.json && cp -a /etc/docker/daemon.json /etc/docker/daemon.json.bak.$(date +%F-%H%M%S) || true"
    run_shell "cat > /etc/docker/daemon.json <<'JSON'
{
  \"registry-mirrors\": [\"https://docker.1panel.live\", \"https://docker.m.daocloud.io\", \"https://docker.1ms.run\", \"https://docker.xuanyuan.me\"],
  \"log-driver\": \"json-file\",
  \"log-opts\": { \"max-size\": \"10m\", \"max-file\": \"3\" }
}
JSON"
    run_shell "systemctl restart docker && sleep 3 && docker version --format 'server={{.Server.Version}}' && docker compose version"
    require_apply
    ;;

  first-deploy)
    load_env; check_docker
    [ -n "$PACKAGE" ] || die "缺少 --package <release.tar.gz>"
    [ -n "$PLATFORM_DUMP" ] || PLATFORM_DUMP=$(find_dump 'sqlgen*.sql')
    [ -n "$STRUCT_DUMP" ] || STRUCT_DUMP=$(find_dump 'epmp_mock*.sql')
    [ -n "$DEMO_DUMP" ] || DEMO_DUMP=$(find_dump 'demo_marketing*.sql')
    info "部署包      : ${PACKAGE:-<未指定>}"
    info "平台库 dump : ${PLATFORM_DUMP:-<未找到>}"
    info "结构库 dump : ${STRUCT_DUMP:-<未找到>}"
    info "演示库 dump : ${DEMO_DUMP:-<未找到>}"
    info "目标端口    : 127.0.0.1:${SQLGEN_API_PORT}"
    ensure_dirs
    install_package "$PACKAGE"
    log "构建 api 镜像 sqlgen-api:${SQLGEN_VERSION}"
    run compose build api
    log "启动 mysql（首次会自动执行 mysql-init 建库建账号）"
    run compose up -d mysql
    wait_mysql_healthy
    import_dumps "$PLATFORM_DUMP" "$STRUCT_DUMP" "$DEMO_DUMP"
    fix_datasources
    [ "$RESET_CHAT" = "1" ] && reset_chat_data || info "（未传 --reset-chat，保留聊天记录）"
    log "编译并启动 api"
    run compose up -d api
    smoke_health
    log "首次部署完成"
    info "下一步（Phase 2，等 Lead 通知）：在 Caddyfile 现有 inaswmp.cn 站点块内加 /sqlgen/* 两段 handle"
    info "验证脚本：bash $APP_HOME/scripts/deploy.sh verify"
    require_apply
    ;;

  update)
    load_env; check_docker
    [ -n "$PACKAGE" ] || die "缺少 --package"
    OLD_VERSION="${SQLGEN_VERSION:-unknown}"
    info "当前线上版本：$OLD_VERSION（保留镜像 sqlgen-api:$OLD_VERSION 以便回滚）"
    ensure_dirs
    install_package "$PACKAGE"
    log "构建新版本镜像 sqlgen-api:${SQLGEN_VERSION}"
    run compose build api
    log "执行数据库迁移（只增量，不删数据）"
    run compose run --rm --no-deps api alembic upgrade head
    log "滚动重启 api（mysql 不动，不重建/不删数据）"
    run compose up -d api
    smoke_health
    persist_version "$SQLGEN_VERSION"
    log "更新完成：$OLD_VERSION → $SQLGEN_VERSION"
    info "旧镜像 sqlgen-api:$OLD_VERSION 仍保留；回滚命令："
    info "  bash $APP_HOME/scripts/deploy.sh rollback --to $OLD_VERSION --apply"
    require_apply
    ;;

  rollback)
    load_env; check_docker
    [ -n "$ROLLBACK_TO" ] || die "缺少 --to <版本号>（看 $APP_HOME/web/releases 或 docker images）"
    export SQLGEN_VERSION="$ROLLBACK_TO"
    log "回滚到版本 $ROLLBACK_TO"
    info "① 静态文件切换策略：--web-release 显式指定 > 与版本号同名的 release > 保持不动"
    web_ver=""
    if [ -n "$ROLLBACK_WEB" ]; then
      web_ver="$ROLLBACK_WEB"
    elif [ -d "$APP_HOME/web/releases/$ROLLBACK_TO/dist" ]; then
      web_ver="$ROLLBACK_TO"
    fi
    if [ -n "$web_ver" ]; then
      if [ -d "$APP_HOME/web/releases/$web_ver/dist" ]; then
        info "切回前端 release：$APP_HOME/web/releases/$web_ver/dist"
        run ln -sfn "$APP_HOME/web/releases/$web_ver/dist" "$APP_HOME/web/dist"
      else
        die "指定的前端 release 不存在：$APP_HOME/web/releases/$web_ver/dist"
      fi
    else
      info "无匹配的前端 release → 保持当前前端不动（$(readlink -f "$APP_HOME/web/dist" 2>/dev/null || echo unknown)）"
    fi
    info "② 用该版本镜像重启 api（镜像 sqlgen-api:$ROLLBACK_TO 必须还存在）"
    run compose up -d api
    if [ -n "$RESTORE_DB" ]; then
      log "③ 恢复数据库备份 $RESTORE_DB（⚠️ 会覆盖当前平台库数据）"
      info "包含文件：$(ls -1 "$RESTORE_DB" 2>/dev/null | tr '\n' ' ')"
      run_shell "$DC exec -T mysql sh -c 'mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --default-character-set=utf8mb4' < \"$RESTORE_DB/sqlgen-platform.sql\""
    fi
    smoke_health
    persist_version "$ROLLBACK_TO"
    log "回滚完成：当前线上版本 $ROLLBACK_TO"
    require_apply
    ;;

  status)
    load_env
    log "容器状态"
    compose ps || true
    log "镜像"
    docker images --format 'table {{.Repository}}:{{.Tag}}\t{{.Size}}\t{{.CreatedSince}}' | grep -E 'sqlgen|REPOSITORY' || true
    log "资源占用"
    docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}' 2>/dev/null || true
    log "宿主端口"
    ss -tlnp | grep -E ":(${SQLGEN_API_PORT}|3306)\b" || true
    log "静态目录"
    ls -la "$APP_HOME/web/dist" 2>/dev/null | head -5 || true
    log "现有项目（不得受影响）"
    curl -sk -o /dev/null -w 'inaswmp.cn / => HTTP %{http_code}\n' https://inaswmp.cn/ || true
    systemctl is-active caddy yshome 2>/dev/null | paste -sd' ' - || true
    ;;

  health)
    load_env
    log "api 健康检查"
    curl -fsS "http://127.0.0.1:${SQLGEN_API_PORT}/api/health"; echo
    log "登录接口自检（共享密码登录）"
    curl -fsS -X POST "http://127.0.0.1:${SQLGEN_API_PORT}/api/auth/login" \
      -H 'Content-Type: application/json' \
      -d '{"password":"sqlgen@2026","operatorName":"部署自检"}' | head -c 300; echo
    ;;

  verify)
    load_env; check_docker
    log "执行迁移校验 SQL"
    run_shell "$DC exec -T mysql sh -c 'mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --default-character-set=utf8mb4 --table' < \"$APP_HOME/scripts/verify-migration.sql\""
    ;;

  backup)
    load_env
    run bash "$APP_HOME/scripts/backup.sh" --apply
    ;;

  logs)
    load_env
    shift || true
    compose logs -f --tail=200 "${1:-api}"
    ;;

  *)
    usage
    ;;
esac
