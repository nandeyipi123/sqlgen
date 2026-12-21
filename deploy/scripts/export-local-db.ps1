# =====================================================================
# 本地导出三库 dump（在本地 Windows 开发机执行，只读，不改本地数据库）
# =====================================================================
# 产物（默认 deploy\dist\dumps\）：
#   sqlgen.sql          平台库全量（知识库/字典/范例/配置/会话——会话随后在服务器清空）
#   epmp_mock.sql       营销结构库（251 表 / 6177 字段，无数据）
#   demo_marketing.sql  演示库（可选，-SkipDemo 跳过）
#
# 说明：
#   * 用 --databases 让 dump 自带 CREATE DATABASE IF NOT EXISTS + USE，服务器直接导入
#   * --single-transaction 保证一致性快照，不锁表（不影响本地正在跑的服务）
#   * 凭据只从参数/环境变量取，不写入任何文件
#
# 用法：
#   pwsh -File deploy\scripts\export-local-db.ps1
#   pwsh -File deploy\scripts\export-local-db.ps1 -SkipDemo
#   pwsh -File deploy\scripts\export-local-db.ps1 -MysqlBinDir 'D:\study\App\Mysql\bin' -RootPassword 'root123'
# =====================================================================
[CmdletBinding()]
param(
    [string]$MysqlBinDir = 'D:\study\App\Mysql\bin',
    [string]$RootPassword = 'root123',
    [string]$OutputDir = (Join-Path (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path 'deploy\dist\dumps'),
    [string[]]$Databases = @('sqlgen','epmp_mock','demo_marketing'),
    [switch]$SkipDemo
)

$ErrorActionPreference = 'Stop'
function Write-Step($msg) { Write-Host "`n== $msg ==" -ForegroundColor Cyan }
function Fail($msg) { Write-Host "`n[FAIL] $msg" -ForegroundColor Red; exit 1 }

if ($SkipDemo) { $Databases = $Databases | Where-Object { $_ -ne 'demo_marketing' } }

$mysql = Join-Path $MysqlBinDir 'mysql.exe'
$mysqldump = Join-Path $MysqlBinDir 'mysqldump.exe'
if (-not (Test-Path $mysqldump)) { Fail "找不到 mysqldump：$mysqldump（用 -MysqlBinDir 指定）" }
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

Write-Step "0. 本地 MySQL 连通性"
$env:MYSQL_PWD = $RootPassword
try {
    $ver = & $mysql -uroot --batch --skip-column-names -e "SELECT VERSION();" 2>$null
    if ($LASTEXITCODE -ne 0) { Fail "本地 MySQL 连不上（root 密码不对或服务未启动）" }
    Write-Host "  MySQL: $ver"
    $dbs = & $mysql -uroot --batch --skip-column-names -e "SHOW DATABASES;" 2>$null
    foreach ($db in $Databases) {
        if ($dbs -notcontains $db) { Fail "本地缺少数据库：$db" }
    }
    Write-Host "  三库均存在：$($Databases -join ', ')"

    Write-Step "1. 行数快照（迁移后逐项对比用）"
    $q = @"
SELECT 't_table_dict' k, COUNT(*) v FROM sqlgen.t_table_dict
UNION ALL SELECT 't_column_dict', COUNT(*) FROM sqlgen.t_column_dict
UNION ALL SELECT 't_glossary', COUNT(*) FROM sqlgen.t_glossary
UNION ALL SELECT 't_sql_example', COUNT(*) FROM sqlgen.t_sql_example
UNION ALL SELECT 't_org_dict', COUNT(*) FROM sqlgen.t_org_dict
UNION ALL SELECT 't_code_dict', COUNT(*) FROM sqlgen.t_code_dict
UNION ALL SELECT 't_prompt_template', COUNT(*) FROM sqlgen.t_prompt_template
UNION ALL SELECT 't_datasource', COUNT(*) FROM sqlgen.t_datasource
UNION ALL SELECT 't_chat_session', COUNT(*) FROM sqlgen.t_chat_session
UNION ALL SELECT 't_chat_message', COUNT(*) FROM sqlgen.t_chat_message
UNION ALL SELECT 't_llm_call_log', COUNT(*) FROM sqlgen.t_llm_call_log
UNION ALL SELECT 'epmp_mock_tables', COUNT(*) FROM information_schema.tables WHERE table_schema='epmp_mock'
UNION ALL SELECT 'epmp_mock_columns', COUNT(*) FROM information_schema.columns WHERE table_schema='epmp_mock'
UNION ALL SELECT 'demo_marketing_tables', COUNT(*) FROM information_schema.tables WHERE table_schema='demo_marketing';
"@
    $counts = & $mysql -uroot --batch --default-character-set=utf8mb4 -e $q 2>$null
    $counts | ForEach-Object { Write-Host "  $_" }
    $counts | Set-Content -Path (Join-Path $OutputDir 'local-counts.txt') -Encoding UTF8

    Write-Step "2. 导出 dump"
    foreach ($db in $Databases) {
        $out = Join-Path $OutputDir "$db.sql"
        Write-Host "  导出 $db → $out ..."
        & $mysqldump -uroot --databases $db --single-transaction --default-character-set=utf8mb4 `
            --routines --triggers --set-gtid-purged=OFF --no-tablespaces --result-file="$out" 2>$null
        if ($LASTEXITCODE -ne 0) { Fail "导出失败：$db" }
        $mb = [math]::Round((Get-Item $out).Length / 1MB, 2)
        Write-Host "  ✓ $db.sql ($mb MB)" -ForegroundColor Green
    }
} finally {
    Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
}

Write-Step "3. 生成校验清单"
$files = Get-ChildItem $OutputDir -File | Where-Object { $_.Name -ne 'sha256sum.txt' }
$lines = foreach ($f in $files) {
    $h = (Get-FileHash $f.FullName -Algorithm SHA256).Hash.ToLower()
    "$h  $($f.Name)"
}
$lines | Set-Content -Path (Join-Path $OutputDir 'sha256sum.txt') -Encoding ASCII

Write-Step "完成"
Get-ChildItem $OutputDir -File | Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,2)}} | Format-Table -AutoSize
Write-Host "上传：scp $OutputDir\*.sql root@8.137.194.102:/opt/sqlgen/uploads/" -ForegroundColor Green
Write-Host "scp $OutputDir\local-counts.txt $OutputDir\sha256sum.txt root@8.137.194.102:/opt/sqlgen/uploads/" -ForegroundColor Green
