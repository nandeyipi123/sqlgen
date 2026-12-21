#!/bin/bash
# =====================================================================
# SQLGen 部署前「只读」探测脚本 —— 不写任何配置、不改任何服务
# =====================================================================
# 用途：每次在甲方服务器上动手前先跑一遍，确认：
#   * 现有项目（Caddy 站点 / systemd 服务 / 端口 / 数据库）现状没变
#   * 目标端口（127.0.0.1:8088）、目录（/opt/sqlgen）、容器名是否被占
#   * 磁盘/内存/内核/防火墙/自启项是否够用
# 输出末尾给出「可安全使用的端口 / 目录 / 容器名 / cron 文件」建议。
#
# 运行：bash preflight.sh            （普通用户也能跑，root 信息更全）
# 本脚本只执行查询命令（ss/docker/nginx -T/systemctl/df/free/...），
# 不会 apt install、不会 restart、不会写 /etc 下任何文件。
# =====================================================================
set -uo pipefail

APP_HOME="${SQLGEN_HOME:-/opt/sqlgen}"
WANT_PORT="${SQLGEN_API_PORT:-8088}"
WANT_CONTAINERS="sqlgen-mysql sqlgen-api"
WANT_VOLUME_DIR="${APP_HOME}/mysql-data"
WANT_CRON="/etc/cron.d/sqlgen"
WANT_SYSTEMD="/etc/systemd/system/sqlgen.service"

hr() { printf '\n===== %s =====\n' "$1"; }
have() { command -v "$1" >/dev/null 2>&1; }
section_of_ports() { ss -tlnp 2>/dev/null || netstat -tlnp 2>/dev/null || echo "(ss/netstat 不可用)"; }

hr "0. 基本信息"
date -Is
echo "hostname : $(hostname 2>/dev/null)"
echo "user     : $(id -un) (uid=$(id -u))"
echo "kernel   : $(uname -r) / $(uname -m)"
if [ -r /etc/os-release ]; then . /etc/os-release; echo "os       : ${PRETTY_NAME:-unknown}"; fi
echo "uptime   : $(uptime -p 2>/dev/null || uptime)"
echo "selinux  : $(getenforce 2>/dev/null || echo '未启用/无')"

hr "1. 资源（磁盘/内存/CPU）"
df -h / /opt /var 2>/dev/null | sed -n '1,10p'
echo ""
df -i / 2>/dev/null | sed -n '1,3p'
echo ""
free -m
echo ""
echo "cpu cores: $(nproc 2>/dev/null || echo '?')"
echo "load     : $(cat /proc/loadavg 2>/dev/null)"

hr "2. 端口占用（重点：80/443/8000/8088/3306）"
section_of_ports | sed -n '1,80p'
echo ""
echo "--- 目标端口 ${WANT_PORT} 检查 ---"
if ss -tln 2>/dev/null | awk '{print $4}' | grep -qE "[:.]${WANT_PORT}$"; then
  echo "⚠️  端口 ${WANT_PORT} 已被占用，请在 /opt/sqlgen/.env 改成其它空闲端口"
  PORT_FREE=0
else
  echo "✅ 端口 ${WANT_PORT} 空闲（且本方案只绑 127.0.0.1）"
  PORT_FREE=1
fi

hr "3. 现有 Web 服务（Caddy / Nginx / 其它）"
echo "--- caddy ---"
if have caddy; then
  echo "caddy: $(caddy version 2>/dev/null | head -1)"
  systemctl is-active caddy 2>/dev/null | sed 's/^/caddy.service: /'
  systemctl cat caddy 2>/dev/null | grep -E '^ExecStart=' | head -2
  CFG=$(systemctl cat caddy 2>/dev/null | sed -n 's/.*--config[= ]\([^ ]*\).*/\1/p' | head -1)
  CFG=${CFG:-/etc/caddy/Caddyfile}
  echo "caddy config: ${CFG}"
  ls -la "${CFG}" 2>/dev/null
  echo "--- caddy site blocks（只读列出，不解析业务逻辑） ---"
  grep -nE '^[^[:space:]#][^[:space:]]*[[:space:]]*\{' "${CFG}" 2>/dev/null | head -20
  echo "--- 现有站点 TLS 证书（letsencrypt/acme 目录只读列举） ---"
  ls /var/lib/caddy/.local/share/caddy/certificates 2>/dev/null | head -10 || echo "(无或不可读)"
else
  echo "(未安装 caddy)"
fi
echo ""
echo "--- nginx ---"
if have nginx; then
  nginx -v 2>&1 | head -1
  systemctl is-active nginx 2>/dev/null | sed 's/^/nginx.service: /'
  ls -la /etc/nginx/conf.d/ 2>/dev/null | head -20
else
  echo "(未安装 nginx)"
fi
echo ""
echo "--- 面板（宝塔 / 1Panel / aaPanel） ---"
for p in /www/server/panel /opt/1panel /www/server/panel/data; do
  [ -e "$p" ] && echo "发现面板目录: $p"
done
[ -x /etc/init.d/bt ] && echo "发现宝塔 init 脚本 /etc/init.d/bt"
echo "(以上若全部无输出 = 没有面板，纯手工运维)"

hr "4. Docker / Compose"
if have docker; then
  docker version --format 'client={{.Client.Version}} server={{.Server.Version}}' 2>/dev/null || docker version 2>/dev/null | sed -n '1,20p'
  docker compose version 2>/dev/null || echo "⚠️ docker compose 插件缺失"
  echo "--- 现有容器（本项目容器名冲突检查） ---"
  docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}' 2>/dev/null
  echo ""
  for c in $WANT_CONTAINERS; do
    if docker ps -a --format '{{.Names}}' 2>/dev/null | grep -qx "$c"; then
      echo "⚠️ 容器名已存在：$c"
    else
      echo "✅ 容器名可用：$c"
    fi
  done
  echo "--- 网络/卷（本项目名冲突检查） ---"
  docker network ls 2>/dev/null
  docker volume ls 2>/dev/null
  docker ps -a --format '{{.Names}}' 2>/dev/null | grep -q '^sqlgen-' \
    && echo "⚠️ 已有 sqlgen-* 容器，可能是旧部署，执行前先确认" \
    || echo "✅ 没有 sqlgen-* 容器"
  echo "--- docker 数据目录 / 存储驱动 ---"
  docker info --format 'docker_root={{.DockerRootDir}} driver={{.Driver}} cgroup={{.CgroupDriver}}' 2>/dev/null
  echo "--- registry mirrors ---"
  docker info --format '{{json .RegistryConfig.Mirrors}}' 2>/dev/null
else
  echo "(未安装 docker —— Phase 1 需 apt install docker.io docker-compose-v2)"
fi

hr "5. systemd 服务现状"
systemctl list-units --type=service --state=running --no-pager 2>/dev/null | sed -n '1,40p'
echo ""
echo "--- 与 sqlgen 相关的自启项冲突检查 ---"
for u in sqlgen.service sqlgen-compose.service; do
  if [ -e "/etc/systemd/system/$u" ]; then echo "⚠️ 已存在单元 $u"; else echo "✅ 无 /etc/systemd/system/$u"; fi
done
echo "docker enabled: $(systemctl is-enabled docker 2>/dev/null || echo 'n/a')"

hr "6. 数据库现状（MySQL/MariaDB）"
if have mysql; then mysql --version; else echo "(未安装 mysql 客户端)"; fi
if have mysqld; then mysqld --version 2>/dev/null; fi
systemctl list-units --type=service --state=running --no-pager 2>/dev/null | grep -Ei 'mysql|mariadb' || echo "✅ 没有运行中的 MySQL/MariaDB 服务"
echo "--- 3306 端口 ---"
ss -tln 2>/dev/null | grep -E '[:.]3306\s' || echo "✅ 3306 未被监听"

hr "7. 防火墙 / 安全组"
if have ufw; then ufw status verbose 2>/dev/null | sed -n '1,30p'; fi
if have firewall-cmd; then echo "--- firewalld ---"; firewall-cmd --state 2>/dev/null; firewall-cmd --list-all 2>/dev/null; fi
echo "--- 本方案端口策略 ---"
echo "api 只绑 127.0.0.1:${WANT_PORT}（公网不直连），Caddy 走宿主 80/443，"
echo "因此 UFW 不需要新增放行；阿里云安全组也不需要为新端口放行。"

hr "8. 定时任务（备份冲突检查）"
echo "--- root crontab ---"
crontab -l 2>/dev/null || echo "(空)"
echo "--- /etc/cron.d ---"
ls -la /etc/cron.d 2>/dev/null
if [ -e "$WANT_CRON" ]; then echo "⚠️ $WANT_CRON 已存在（可能是旧部署）"; else echo "✅ cron 文件名可用：$WANT_CRON"; fi
echo "--- 现有 crontab 里是否有 sqlgen-backup ---"
grep -R "sqlgen" /etc/cron.d /var/spool/cron 2>/dev/null | head -10 || echo "(无)"

hr "9. 目标目录"
if [ -e "$APP_HOME" ]; then
  echo "⚠️ $APP_HOME 已存在，内容如下（先确认是不是旧部署）："
  ls -la "$APP_HOME" | head -30
  [ -d "$WANT_VOLUME_DIR" ] && du -sh "$WANT_VOLUME_DIR" 2>/dev/null
else
  echo "✅ $APP_HOME 不存在，可安全创建"
fi

hr "10. 建议（本脚本不改任何东西，以下供 Lead/甲方确认）"
echo "宿主端口      : $([ "$PORT_FREE" = 1 ] && echo "127.0.0.1:${WANT_PORT}（仅回环）✅" || echo "127.0.0.1:${WANT_PORT} 被占用，请换端口 ⚠️")"
echo "项目目录      : ${APP_HOME}（/opt 下，与现有 /srv 项目物理隔离）"
echo "容器名        : ${WANT_CONTAINERS}（compose project=sqlgen）"
echo "数据目录      : ${WANT_VOLUME_DIR}（bind mount，独立于任何现有数据库）"
echo "日志            : docker json-file（10m×3）+ ${APP_HOME}/logs"
echo "备份目录      : ${APP_HOME}/backups（保留 ${SQLGEN_BACKUP_KEEP_DAYS:-7} 天）"
echo "cron 文件     : ${WANT_CRON}（新文件，不修改现有 ${WANT_CRON} 之外的任何 cron）"
echo "systemd 单元  : ${WANT_SYSTEMD}（可选，新文件）"
echo "公网入口      : 现有 Caddy 的 inaswmp.cn 站点块内【追加】/sqlgen/* 两段 handle（子路径，Phase 2）"
echo ""
echo "提示：本脚本全程只读。以上任何 ⚠️ 项都需要先与 Lead/甲方确认后再动手。"
