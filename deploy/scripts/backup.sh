#!/bin/bash
# =====================================================================
# SQLGen 备份脚本（修订版 v2）
# =====================================================================
# 备份内容（每次一个时间戳目录）：
#   sqlgen-platform.sql.gz   平台库全量（知识库/字典/范例/配置/用户关系）—— 最重要
#   epmp_mock-schema.sql.gz  营销结构库 DDL（251 表，无数据）
#   demo_marketing.sql.gz    演示库（可选，有数据）
#   web-dist.tar.gz          当前前端静态产物（回滚用）
#   docker-compose.yml       compose 快照
#   dot-env.bak              /opt/sqlgen/.env（含密钥！目录权限 700）
#   docker-images.txt        当前镜像 tag（回滚要知道用哪个）
#   version.txt              版本号 + 时间 + 主机
#   sha256sum.txt            校验清单
#
# 安全约定：默认 dry-run；只有 --apply 才真正写文件。
#
# 用法：
#   bash backup.sh                                        # dry-run，只打印
#   bash backup.sh --apply                                # 立即备份
#   bash backup.sh --install-cron --apply                 # 安装每天 03:10 的 cron（新文件 /etc/cron.d/sqlgen）
#   bash backup.sh --restore /opt/sqlgen/backups/2026-11-23-031000 --apply
#   可选：--keep N（保留天数，默认取 .env 的 SQLGEN_BACKUP_KEEP_DAYS=7）
#         --skip-demo（不备演示库）
# =====================================================================
set -uo pipefail

APP_HOME="${SQLGEN_HOME:-/opt/sqlgen}"
ENV_FILE="$APP_HOME/.env"
COMPOSE_FILE="$APP_HOME/docker-compose.yml"
PROJECT="sqlgen"
CRON_FILE="/etc/cron.d/sqlgen"
APPLY=0
INSTALL_CRON=0
RESTORE_DIR=""
KEEP=""
SKIP_DEMO=0

while [ $# -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --install-cron) INSTALL_CRON=1 ;;
    --restore) RESTORE_DIR="${2:-}"; shift ;;
    --keep) KEEP="${2:-}"; shift ;;
    --skip-demo) SKIP_DEMO=1 ;;
    -h|--help) sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "未知参数：$1" >&2; exit 2 ;;
  esac
  shift
done

log()  { printf '\n== %s ==\n' "$*"; }
info() { printf '  %s\n' "$*"; }
die()  { printf '\n❌ %s\n' "$*" >&2; exit 1; }

[ -f "$ENV_FILE" ] || die "缺少 $ENV_FILE"
set -a; . "$ENV_FILE"; set +a
: "${SQLGEN_BACKUP_DIR:=$APP_HOME/backups}"
: "${SQLGEN_BACKUP_KEEP_DAYS:=7}"
: "${KEEP:=$SQLGEN_BACKUP_KEEP_DAYS}"
: "${SQLGEN_VERSION:=unknown}"

compose_mysql_dump() { # $1=extra args... ; writes stdout
  docker compose --project-name "$PROJECT" -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
    exec -T mysql sh -c "mysqldump -uroot -p\"\$MYSQL_ROOT_PASSWORD\" --single-transaction --default-character-set=utf8mb4 --set-gtid-purged=OFF --no-tablespaces $*"
}

install_cron() {
  log "安装每日备份 cron（新文件：$CRON_FILE）"
  [ -e "$CRON_FILE" ] && info "⚠️ $CRON_FILE 已存在，将先备份再覆盖"
  info "内容：10 3 * * * root /bin/bash $APP_HOME/scripts/backup.sh --apply >> $APP_HOME/logs/backup.log 2>&1"
  if [ "$APPLY" = "1" ]; then
    mkdir -p "$APP_HOME/logs"
    [ -e "$CRON_FILE" ] && cp -a "$CRON_FILE" "$CRON_FILE.bak.$(date +%F-%H%M%S)"
    cat > "$CRON_FILE" <<CRON
# SQLGen 每日备份（本文件由 SQLGen 部署包创建，不影响其它 cron 文件）
# 备份到 ${SQLGEN_BACKUP_DIR}，保留 ${KEEP} 天
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
10 3 * * * root /bin/bash $APP_HOME/scripts/backup.sh --apply >> $APP_HOME/logs/backup.log 2>&1
CRON
    chmod 644 "$CRON_FILE"
    info "已写入 $CRON_FILE（cron 自动生效，无需重启 cron）"
  fi
}

do_restore() {
  local dir="$1"
  [ -d "$dir" ] || die "备份目录不存在：$dir"
  log "⚠️ 从备份恢复平台库（会覆盖当前 sqlgen 库数据）"
  info "备份目录：$dir"
  info "恢复文件：$dir/sqlgen-platform.sql.gz"
  [ -f "$dir/sqlgen-platform.sql.gz" ] || die "缺少 sqlgen-platform.sql.gz"
  if [ "$APPLY" = "1" ]; then
    printf '  为了安全，请输入大写的 YES 确认恢复：'
    read -r answer
    [ "$answer" = "YES" ] || die "已取消"
    # dump 里包含 DROP TABLE IF EXISTS，直接导入即可覆盖
    compose_mysql_dump 2>/dev/null >/dev/null || true  # 确保容器可连
    docker compose --project-name "$PROJECT" -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
      exec -T mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" --default-character-set=utf8mb4' \
      < <(gzip -dc "$dir/sqlgen-platform.sql.gz") || die "恢复失败"
    log "平台库已恢复；请执行：bash $APP_HOME/scripts/deploy.sh verify"
  fi
}

do_backup() {
  local stamp dir
  stamp=$(date +%Y-%m-%d-%H%M%S)
  dir="$SQLGEN_BACKUP_DIR/$stamp"
  log "备份目标：$dir"
  info "保留天数：$KEEP"
  info "平台库：sqlgen（全量）/ 结构库：epmp_mock（仅 DDL）/ 演示库：$([ "$SKIP_DEMO" = 1 ] && echo 跳过 || echo demo_marketing)"

  if [ "$APPLY" = "1" ]; then
    mkdir -p "$dir" || die "无法创建备份目录"
    chmod 700 "$dir"
    # 1) 平台库全量（最重要）
    if ! compose_mysql_dump "sqlgen" 2>/dev/null | gzip -c > "$dir/sqlgen-platform.sql.gz"; then
      die "平台库备份失败（mysqldump）"
    fi
    info "✓ sqlgen-platform.sql.gz ($(du -h "$dir/sqlgen-platform.sql.gz" | cut -f1))"
    # 2) 结构库仅 DDL
    compose_mysql_dump "--no-data epmp_mock" 2>/dev/null | gzip -c > "$dir/epmp_mock-schema.sql.gz" \
      && info "✓ epmp_mock-schema.sql.gz ($(du -h "$dir/epmp_mock-schema.sql.gz" | cut -f1))"
    # 3) 演示库（可选）
    if [ "$SKIP_DEMO" != "1" ]; then
      compose_mysql_dump "demo_marketing" 2>/dev/null | gzip -c > "$dir/demo_marketing.sql.gz" \
        && info "✓ demo_marketing.sql.gz ($(du -h "$dir/demo_marketing.sql.gz" | cut -f1))"
    fi
    # 4) 前端静态产物
    tar -czhf "$dir/web-dist.tar.gz" -C "$APP_HOME/web" dist 2>/dev/null \
      && info "✓ web-dist.tar.gz ($(du -h "$dir/web-dist.tar.gz" | cut -f1))"
    # 5) compose / .env / 镜像 tag / 版本信息
    cp -a "$COMPOSE_FILE" "$dir/docker-compose.yml" 2>/dev/null || true
    cp -a "$ENV_FILE" "$dir/dot-env.bak" && chmod 600 "$dir/dot-env.bak"
    docker images --format '{{.Repository}}:{{.Tag}} {{.ID}}' | grep '^sqlgen-' > "$dir/docker-images.txt" 2>/dev/null || true
    {
      echo "version=$SQLGEN_VERSION"
      echo "backup_at=$(date -Is)"
      echo "host=$(hostname)"
      echo "alembic=$(printf 'SELECT version_num FROM sqlgen.alembic_version;\n' | docker compose --project-name "$PROJECT" -f "$COMPOSE_FILE" --env-file "$ENV_FILE" exec -T mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -N -B' 2>/dev/null | head -1)"
      echo "mysql_image=$(docker inspect -f '{{.Config.Image}}' sqlgen-mysql 2>/dev/null)"
      echo "api_image=$(docker inspect -f '{{.Config.Image}}' sqlgen-api 2>/dev/null)"
    } > "$dir/version.txt"
    ( cd "$dir" && sha256sum ./* > sha256sum.txt 2>/dev/null || true )
    info "✓ 备份完成：$dir"
    # 6) 清理过期备份
    if [ -d "$SQLGEN_BACKUP_DIR" ]; then
      find "$SQLGEN_BACKUP_DIR" -maxdepth 1 -mindepth 1 -type d -name '20*' -mtime +"$KEEP" -print -exec rm -rf {} \; 2>/dev/null \
        | sed 's/^/  清理过期备份：/'
    fi
    info "当前备份："; ls -1dt "$SQLGEN_BACKUP_DIR"/*/ 2>/dev/null | head -5 | sed 's/^/  /'
  else
    info ""
    info "（dry-run）将执行："
    info "  mkdir -p $dir && chmod 700 $dir"
    info "  mysqldump sqlgen | gzip > $dir/sqlgen-platform.sql.gz"
    info "  mysqldump --no-data epmp_mock | gzip > $dir/epmp_mock-schema.sql.gz"
    [ "$SKIP_DEMO" != "1" ] && info "  mysqldump demo_marketing | gzip > $dir/demo_marketing.sql.gz"
    info "  tar -czf $dir/web-dist.tar.gz -C $APP_HOME/web dist"
    info "  cp .env / docker-compose.yml / docker-images.txt / version.txt / sha256sum.txt"
    info "  find 清理 $KEEP 天前的备份目录"
    info ""
    info "加 --apply 才会真正执行。"
  fi
}

# ---------------------------------------------------------------- main
if [ -n "$RESTORE_DIR" ]; then
  do_restore "$RESTORE_DIR"
  exit 0
fi

do_backup

if [ "$INSTALL_CRON" = "1" ]; then
  install_cron
fi
