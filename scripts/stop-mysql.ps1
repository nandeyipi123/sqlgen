# 停止本地 MySQL
Get-Process mysqld -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Host "停止 mysqld PID=$($_.Id)"
    Stop-Process -Id $_.Id -Force
}
Start-Sleep -Seconds 1
$still = Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue
if ($still) { Write-Host "⚠️ 3306 仍在监听" -ForegroundColor Yellow } else { Write-Host "✅ MySQL 已停止" -ForegroundColor Green }
