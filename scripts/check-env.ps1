# 环境自检：一键检查开发环境是否就绪
# 用法: .\scripts\check-env.ps1
$ok = $true
function Check($name, $cond, $detail) {
    if ($cond) { Write-Host "  [OK]   $name  $detail" -ForegroundColor Green }
    else       { Write-Host "  [FAIL] $name  $detail" -ForegroundColor Red; $script:ok = $false }
}

Write-Host "`n=== 1. 运行时 ==="
$py = (Get-Command python -ErrorAction SilentlyContinue)
Check "Python" ($py -ne $null) $(if ($py) { (& python --version 2>&1) } else { '未安装' })
$uv = (Get-Command uv -ErrorAction SilentlyContinue)
Check "uv" ($uv -ne $null) $(if ($uv) { (& uv --version 2>&1) } else { '未安装（可选，建议装）' })
$node = (Get-Command node -ErrorAction SilentlyContinue)
Check "Node.js" ($node -ne $null) $(if ($node) { "v$(& node -v)" } else { '未安装' })
Check "npm" ((Get-Command npm -ErrorAction SilentlyContinue) -ne $null) ""

Write-Host "`n=== 2. MySQL ==="
$mysqlBin = 'D:\study\App\Mysql\bin\mysql.exe'
Check "mysql.exe" (Test-Path $mysqlBin) $mysqlBin
$listen = Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue
Check "3306 监听" ($listen -ne $null) $(if ($listen) { "PID $($listen[0].OwningProcess)" } else { '未启动，执行 .\scripts\start-mysql.ps1' })

if ((Test-Path $mysqlBin) -and $listen) {
    $v = & $mysqlBin --user=root --password=root123 -e "SELECT VERSION();" 2>$null
    Check "root 可登录 (root/root123)" ($LASTEXITCODE -eq 0) ($v | Select-Object -Last 1)
    $dbs = & $mysqlBin --user=root --password=root123 -e "SHOW DATABASES;" 2>$null
    Check "库 sqlgen" ($dbs -match 'sqlgen') ""
    Check "库 demo_marketing" ($dbs -match 'demo_marketing') ""
    $ro = & $mysqlBin --user=sqlgen_ro --password=sqlgen_ro_2026 --database=demo_marketing -e "SELECT COUNT(*) FROM c_khxx;" 2>$null
    Check "只读账号 sqlgen_ro" ($LASTEXITCODE -eq 0) "客户表行数 $($ro | Select-Object -Last 1)"
    $cnt = & $mysqlBin --user=root --password=root123 -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='demo_marketing';" 2>$null
    Check "示例库表数" ($cnt | Select-Object -Last 1) "$($cnt | Select-Object -Last 1) 张（期望 9）"
}

Write-Host "`n=== 3. 大模型 ==="
Check "DEEPSEEK_API_KEY" ($env:DEEPSEEK_API_KEY -ne $null -and $env:DEEPSEEK_API_KEY.Length -gt 10) $(if ($env:DEEPSEEK_API_KEY) { "长度 $($env:DEEPSEEK_API_KEY.Length)" } else { '未设置（M2 联调前必须设置）' })
if ($env:DEEPSEEK_API_KEY) {
    try {
        $r = Invoke-WebRequest -Uri 'https://api.deepseek.com/models' -Headers @{ Authorization = "Bearer $($env:DEEPSEEK_API_KEY)" } -TimeoutSec 15 -UseBasicParsing
        Check "DeepSeek API 连通" ($r.StatusCode -eq 200) "HTTP $($r.StatusCode)"
    } catch { Check "DeepSeek API 连通" $false $_.Exception.Message }
}

Write-Host "`n=== 4. 端口 ==="
foreach ($p in @(8080, 5173)) {
    $used = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    Check "端口 $p 空闲" ($used -eq $null) $(if ($used) { '被占用' } else { '' })
}

Write-Host ""
if ($ok) { Write-Host "✅ 环境自检全部通过" -ForegroundColor Green; exit 0 }
else { Write-Host "⚠️ 存在未通过项，见上面 [FAIL]" -ForegroundColor Yellow; exit 1 }
