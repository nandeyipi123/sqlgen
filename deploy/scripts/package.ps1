# =====================================================================
# SQLGen 部署包打包脚本（在本地 Windows 开发机执行）
# =====================================================================
# 产物：deploy\dist\sqlgen-release-<版本号>.tar.gz
# 内容（服务器上解压到 /opt/sqlgen 用）：
#   sqlgen-release-<ver>/
#   ├─ docker-compose.yml
#   ├─ .env.example
#   ├─ caddy-sqlgen.caddyfile
#   ├─ README.md
#   ├─ mysql-init/01-init.sh
#   ├─ scripts/{deploy.sh,backup.sh,preflight.sh,verify-migration.sql}
#   ├─ api-build/{Dockerfile, pyproject.toml, uv.lock, alembic.ini, alembic/, app/}
#   └─ web/dist/…
#
# 注意：
#   * 绝不把 server/.env（含密钥）、.venv、__pycache__、tests、node_modules 打进包
#   * 默认【不重新构建前端】，直接用 web/dist 现有产物；
#     甲方要求前端改「子路径打包」后，用 -RebuildWeb 重新构建再打包
#
# 用法：
#   pwsh -File deploy\scripts\package.ps1                       # 用现有 dist，版本=日期
#   pwsh -File deploy\scripts\package.ps1 -Version 20261123
#   pwsh -File deploy\scripts\package.ps1 -Version 20261201 -RebuildWeb
# =====================================================================
[CmdletBinding()]
param(
    [string]$Version = (Get-Date -Format 'yyyyMMdd-HHmm'),
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path.TrimEnd('\'),
    [string]$OutputDir = '',
    [switch]$RebuildWeb,
    [switch]$SkipWeb
)

$ErrorActionPreference = 'Stop'
if (-not $OutputDir) { $OutputDir = Join-Path $ProjectRoot 'deploy\dist' }
$ServerDir = Join-Path $ProjectRoot 'server'
$WebDir = Join-Path $ProjectRoot 'web'
$DeployDir = Join-Path $ProjectRoot 'deploy'
$StageRoot = Join-Path $DeployDir 'release-staging'
$StageName = "sqlgen-release-$Version"
$StageDir = Join-Path $StageRoot $StageName

function Write-Step($msg) { Write-Host "`n== $msg ==" -ForegroundColor Cyan }
function Fail($msg) { Write-Host "`n[FAIL] $msg" -ForegroundColor Red; exit 1 }

Write-Step "0. 检查输入"
if (-not (Test-Path (Join-Path $ServerDir 'app\main.py'))) { Fail "找不到后端目录：$ServerDir" }
if (-not (Test-Path (Join-Path $ServerDir 'uv.lock'))) { Fail "找不到 server/uv.lock（uv 锁文件）" }
$distDir = Join-Path $WebDir 'dist'
if (-not $SkipWeb) {
    if ($RebuildWeb) {
        Write-Host "  重新构建前端（npm run build，可能 1~2 分钟）..."
        Push-Location $WebDir
        try {
            if (-not (Test-Path 'node_modules')) { & npm ci; if ($LASTEXITCODE -ne 0) { Fail 'npm ci 失败' } }
            & npm run build
            if ($LASTEXITCODE -ne 0) { Fail 'npm run build 失败（先看 vue-tsc 报错）' }
        } finally { Pop-Location }
    }
    if (-not (Test-Path (Join-Path $distDir 'index.html'))) {
        Fail "缺少 web/dist/index.html。先 cd web; npm install; npm run build（或加 -RebuildWeb）"
    }
    # 提醒 dist 是否旧于源码（不强制，避免误判）
    $srcNewest = Get-ChildItem (Join-Path $WebDir 'src') -Recurse -File |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    $distTime = (Get-Item (Join-Path $distDir 'index.html')).LastWriteTime
    if ($srcNewest -and $srcNewest.LastWriteTime -gt $distTime) {
        Write-Host "  [WARN] web/src 有文件比 dist 新（$($srcNewest.LastWriteTime) > $distTime），dist 可能是旧的" -ForegroundColor Yellow
        Write-Host "         如需最新前端请加 -RebuildWeb；本包继续使用现有 dist。" -ForegroundColor Yellow
    }
}

Write-Step "1. 准备 staging：$StageDir"
if (Test-Path $StageDir) { Remove-Item $StageDir -Recurse -Force }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $StageDir 'scripts') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $StageDir 'mysql-init') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $StageDir 'api-build') | Out-Null

Write-Step "2. 复制部署配置"
Copy-Item (Join-Path $DeployDir 'docker-compose.yml') $StageDir
Copy-Item (Join-Path $DeployDir '.env.example') $StageDir
Copy-Item (Join-Path $DeployDir 'caddy-sqlgen.caddyfile') $StageDir
Copy-Item (Join-Path $DeployDir 'README.md') $StageDir
Copy-Item (Join-Path $DeployDir 'Dockerfile.api') (Join-Path $StageDir 'api-build\Dockerfile')
Copy-Item (Join-Path $DeployDir 'mysql-init\01-init.sh') (Join-Path $StageDir 'mysql-init')
foreach ($s in 'deploy.sh','backup.sh','preflight.sh','verify-migration.sql') {
    Copy-Item (Join-Path $DeployDir "scripts\$s") (Join-Path $StageDir 'scripts')
}

Write-Step "3. 复制后端代码到 api-build/（排除 .venv/.env/缓存/tests）"
$items = @('app','alembic','alembic.ini','pyproject.toml','uv.lock','.python-version')
foreach ($it in $items) {
    $src = Join-Path $ServerDir $it
    if (-not (Test-Path $src)) { Write-Host "  [WARN] 缺少 $it，跳过" -ForegroundColor Yellow; continue }
    Copy-Item $src (Join-Path $StageDir 'api-build') -Recurse -Force
}
# 清理缓存/敏感文件（镜像构建不需要，且 .env 绝不能进包）
$junk = Get-ChildItem (Join-Path $StageDir 'api-build') -Recurse -Force |
    Where-Object { $_.Name -in @('__pycache__','.pytest_cache','.env','.venv','tests','.mypy_cache','.ruff_cache') }
foreach ($j in $junk) { Remove-Item $j.FullName -Recurse -Force }
$leaked = Get-ChildItem (Join-Path $StageDir 'api-build') -Recurse -File -Filter '.env' -Force
if ($leaked) { Fail "api-build 里混入了 .env，已中止（绝不能把密钥打进包）" }

if (-not $SkipWeb) {
    Write-Step "4. 复制前端静态产物到 web/dist/"
    New-Item -ItemType Directory -Force -Path (Join-Path $StageDir 'web') | Out-Null
    Copy-Item $distDir (Join-Path $StageDir 'web\dist') -Recurse -Force
} else {
    Write-Host "`n== 4. 按要求跳过前端（-SkipWeb）==" -ForegroundColor Yellow
}

Write-Step "5. 自检：绝对不能有密钥文件"
$suspect = Get-ChildItem $StageDir -Recurse -File -Force |
    Where-Object {
        $_.Name -eq '.env' -or $_.Name -like '*.pem' -or $_.Name -like '*.key' -or
        $_.Name -like 'id_rsa*' -or $_.Name -like '*.sql'
    } |
    Where-Object { $_.Name -ne 'verify-migration.sql' }
if ($suspect) { $suspect | ForEach-Object { Write-Host "  可疑文件：$($_.FullName)" -ForegroundColor Red }; Fail '部署包里发现疑似密钥/数据文件' }

Write-Step "6. 生成 tar.gz"
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$tarPath = Join-Path $OutputDir "$StageName.tar.gz"
if (Test-Path $tarPath) { Remove-Item $tarPath -Force }
Push-Location $StageRoot
try {
    & tar -czf $tarPath $StageName
    if ($LASTEXITCODE -ne 0) { Fail 'tar 打包失败' }
} finally { Pop-Location }

# 校验包内路径（顶层必须是 sqlgen-release-<ver>/）
$listing = & tar -tzf $tarPath | Select-Object -First 3
Write-Host "  包内前 3 项：$($listing -join ' | ')"

$hash = (Get-FileHash $tarPath -Algorithm SHA256).Hash.ToLower()
$sizeMb = [math]::Round((Get-Item $tarPath).Length / 1MB, 2)
@"
版本      : $Version
产物      : $tarPath
大小      : $sizeMb MB
SHA256    : $hash
前端dist  : $(if ($SkipWeb) { '（跳过）' } elseif ($RebuildWeb) { '已重新构建' } else { '沿用现有 web/dist' })
"@ | Write-Host

Write-Host "`n下一步（上传到服务器）：" -ForegroundColor Green
Write-Host "  scp `"$tarPath`" root@8.137.194.102:/opt/sqlgen/uploads/" -ForegroundColor Green
Write-Host "  # 服务器上： bash /opt/sqlgen/scripts/deploy.sh first-deploy --package /opt/sqlgen/uploads/$StageName.tar.gz --reset-chat --apply" -ForegroundColor Green
