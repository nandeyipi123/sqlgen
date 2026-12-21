# 启动本地 MySQL（便携版 D:\study\App\Mysql）
# 用法: .\scripts\start-mysql.ps1
$ErrorActionPreference = 'Stop'
$root = 'D:\study\App\Mysql'

if (-not (Test-Path "$root\bin\mysqld.exe")) { Write-Host "❌ 找不到 $root\bin\mysqld.exe" -ForegroundColor Red; exit 1 }

$listening = Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    Write-Host "✅ MySQL 已在运行 (端口 3306, PID $($listening[0].OwningProcess))" -ForegroundColor Green
    exit 0
}

Start-Process -FilePath "$root\bin\mysqld.exe" `
    -ArgumentList @("--defaults-file=$root\my.ini", "--console") `
    -RedirectStandardOutput "$root\data\console.log" `
    -RedirectStandardError "$root\data\console.err.log" `
    -WindowStyle Hidden | Out-Null

for ($i = 1; $i -le 20; $i++) {
    Start-Sleep -Milliseconds 800
    if (Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue) {
        Write-Host "✅ MySQL 已启动 (端口 3306, 等待 $([math]::Round($i*0.8,1))s)" -ForegroundColor Green
        exit 0
    }
}
Write-Host "❌ 启动失败，请查看 $root\data\console.err.log" -ForegroundColor Red
Get-Content "$root\data\console.err.log" -Tail 10 -ErrorAction SilentlyContinue
exit 1
