#!/bin/bash
# =====================================================================
# SQLGen MySQL 初始化脚本（只在 sqlgen_mysql_data 数据卷为空时执行一次）
# =====================================================================
# 由官方 mysql:8.0 镜像的 docker-entrypoint 在首次启动时调用。
# 密码全部来自容器环境变量（docker-compose.yml 从 /opt/sqlgen/.env 注入），
# 本文件不含任何明文密码。
#
# 创建内容：
#   sqlgen         平台库（读写账号 sqlgen_app，Alembic 迁移也要 DDL 权限 → 给 ALL）
#   epmp_mock      结构库（只读账号 epmp_ro；DDL 导入用 sqlgen_struct）
#   demo_marketing 演示库（只读账号 sqlgen_ro）—— 不导入数据也先建库，避免连接报 Unknown database
#
# 字符集/时区与本地一致：utf8mb4 / utf8mb4_0900_ai_ci / +08:00
# 注意：MySQL 官方镜像只在数据目录为空时执行本脚本；已有数据卷时重跑不会生效。
# =====================================================================
set -euo pipefail

echo "[sqlgen-init] 开始创建数据库与账号 ..."

: "${SQLGEN_DB_APP_PASSWORD:?缺少 SQLGEN_DB_APP_PASSWORD（compose 应从 .env 注入）}"
: "${SQLGEN_DB_RO_PASSWORD:?缺少 SQLGEN_DB_RO_PASSWORD}"
: "${SQLGEN_DB_EPMP_PASSWORD:?缺少 SQLGEN_DB_EPMP_PASSWORD}"
: "${SQLGEN_DB_STRUCT_PASSWORD:?缺少 SQLGEN_DB_STRUCT_PASSWORD}"
: "${MYSQL_ROOT_PASSWORD:?缺少 MYSQL_ROOT_PASSWORD}"

# 官方镜像初始化阶段的临时实例默认监听 socket，这里走 socket 连接
mysql --protocol=socket -uroot -p"${MYSQL_ROOT_PASSWORD}" --default-character-set=utf8mb4 <<SQL
-- ① 三个库（平台库 / 结构库 / 演示库）
CREATE DATABASE IF NOT EXISTS \`sqlgen\`
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS \`epmp_mock\`
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS \`demo_marketing\`
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- ② 平台库读写账号（后端 DB_PLATFORM_URL；Alembic 需要建表/改表权限）
CREATE USER IF NOT EXISTS 'sqlgen_app'@'%' IDENTIFIED BY '${SQLGEN_DB_APP_PASSWORD}';
ALTER USER 'sqlgen_app'@'%' IDENTIFIED BY '${SQLGEN_DB_APP_PASSWORD}';
GRANT ALL PRIVILEGES ON \`sqlgen\`.* TO 'sqlgen_app'@'%';

-- ③ 演示库只读账号（数据源 ds_id=1 使用；严禁给写权限）
CREATE USER IF NOT EXISTS 'sqlgen_ro'@'%' IDENTIFIED BY '${SQLGEN_DB_RO_PASSWORD}';
ALTER USER 'sqlgen_ro'@'%' IDENTIFIED BY '${SQLGEN_DB_RO_PASSWORD}';
GRANT SELECT ON \`demo_marketing\`.* TO 'sqlgen_ro'@'%';

-- ④ 营销结构库只读账号（数据源 ds_id=2 使用；试跑/EXPLAIN 只需要 SELECT）
CREATE USER IF NOT EXISTS 'epmp_ro'@'%' IDENTIFIED BY '${SQLGEN_DB_EPMP_PASSWORD}';
ALTER USER 'epmp_ro'@'%' IDENTIFIED BY '${SQLGEN_DB_EPMP_PASSWORD}';
GRANT SELECT ON \`epmp_mock\`.* TO 'epmp_ro'@'%';

-- ⑤ 结构库写入账号（DB_STRUCT_URL：管理端「DDL 导入」把单表建到 epmp_mock）
CREATE USER IF NOT EXISTS 'sqlgen_struct'@'%' IDENTIFIED BY '${SQLGEN_DB_STRUCT_PASSWORD}';
ALTER USER 'sqlgen_struct'@'%' IDENTIFIED BY '${SQLGEN_DB_STRUCT_PASSWORD}';
GRANT ALL PRIVILEGES ON \`epmp_mock\`.* TO 'sqlgen_struct'@'%';

FLUSH PRIVILEGES;
SQL

echo "[sqlgen-init] 完成：sqlgen / epmp_mock / demo_marketing + 4 个账号"
