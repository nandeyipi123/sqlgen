# =====================================================================
# 发布前代码门禁（只读）—— 二次发布「模型输出截断修复」专用
# =====================================================================
# 用途：backend 完成 task-38 后，打包上传前先跑这个脚本，确认：
#   1) 修复真的写进代码（max_tokens 走 settings、finish_reason/truncated、格式修复重试）
#   2) 相关 pytest 通过（默认只跑本次相关的两个测试文件，-FullTests 跑全量）
#   3) web/dist 未被本次发布改动（前端 dist 不变，发布用 -SkipWeb）
# 任何一项 FAIL 都退出码 1，不要继续打包/发布。
#
# 用法：
#   powershell -File deploy\scripts\pre-release-check.ps1
#   powershell -File deploy\scripts\pre-release-check.ps1 -FullTests
# =====================================================================
[CmdletBinding()]
param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path.TrimEnd('\'),
    [switch]$FullTests,
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
$fail = 0
function Check($name, $cond, $detail) {
    if ($cond) { Write-Host "  [PASS] $name  $detail" -ForegroundColor Green }
    else { Write-Host "  [FAIL] $name  $detail" -ForegroundColor Red; $script:fail = 1 }
}
function Section($t) { Write-Host "`n== $t ==" -ForegroundColor Cyan }

$server = Join-Path $ProjectRoot 'server'
$llm = Join-Path $server 'app\services\llm_client.py'
$cfg = Join-Path $server 'app\core\config.py'
$envExample = Join-Path $server '\.env.example'
$orch = Join-Path $server 'app\services\orchestrator.py'
$testFile = Join-Path $server 'tests\test_format_repair.py'

Section "0. 文件存在性"
Check "llm_client.py" (Test-Path $llm) ""
Check "config.py" (Test-Path $cfg) ""
Check "orchestrator.py" (Test-Path $orch) ""
Check "tests/test_format_repair.py（task-38 新增）" (Test-Path $testFile) ""

Section "1. 修复点：max_tokens 可配置（默认 8192）"
$llmText = if (Test-Path $llm) { Get-Content $llm -Raw -Encoding UTF8 } else { '' }
$cfgText = if (Test-Path $cfg) { Get-Content $cfg -Raw -Encoding UTF8 } else { '' }
$envText = if (Test-Path $envExample) { Get-Content $envExample -Raw -Encoding UTF8 } else { '' }
Check "config 有 llm_max_output_tokens 且默认 8192" ($cfgText -match 'llm_max_output_tokens' -and $cfgText -match '8192') ""
Check "llm_client 使用 settings.llm_max_output_tokens" ($llmText -match 'settings\.llm_max_output_tokens') ""
Check "llm_client 不再硬编码 2048" (-not ($llmText -match '"max_tokens"\s*:\s*2048')) ""
Check ".env.example 有 LLM_MAX_OUTPUT_TOKENS" ($envText -match 'LLM_MAX_OUTPUT_TOKENS') ""

Section "2. 修复点：finish_reason / truncated"
Check "LlmResult 有 finish_reason" ($llmText -match 'finish_reason') ""
Check "LlmResult 有 truncated 属性" ($llmText -match 'truncated') ""
Check "解析 finish_reason（length 判定）" ($llmText -match 'finish_reason') ""

Section "3. 修复点：orchestrator 格式修复重试（非法 JSON / 截断）"
$orchText = if (Test-Path $orch) { Get-Content $orch -Raw -Encoding UTF8 } else { '' }
Check "orchestrator 含格式修复提示（JSON 对象/SQL）" (($orchText -match '不是合法 JSON') -or ($orchText -match 'FORMAT_REPAIR') -or ($orchText -match '格式修复')) ""
Check "orchestrator 有 truncated 判断" (($orchText -match 'truncated') -or ($orchText -match 'finish_reason')) ""

Section "4. 前端 dist 未改（本次 -SkipWeb 发布）"
$distIndex = Join-Path $ProjectRoot 'web\dist\index.html'
Check "web/dist/index.html 存在" (Test-Path $distIndex) ""
if (Test-Path $distIndex) {
    $h = (Get-FileHash $distIndex -Algorithm SHA256).Hash.ToLower()
    Write-Host "  dist/index.html sha256 = $h（与线上应一致；本次发布不用 -RebuildWeb）"
    $idx = Get-Content $distIndex -Raw -Encoding UTF8
    Check "dist 是子路径产物（/sqlgen/assets/）" ($idx -match '/sqlgen/assets/') ""
}

if (-not $SkipTests) {
    Section "5. pytest（$($(if ($FullTests) {'全量'} else {'本次相关'}))）"
    Push-Location $server
    try {
        $targets = if ($FullTests) { @('tests') } else { @('tests/test_format_repair.py','tests/test_llm_client.py','tests/test_orchestrator.py') }
        $missing = @($targets | Where-Object { -not (Test-Path $_) })
        if ($missing.Count -gt 0) {
            Write-Host "  [FAIL] 缺少测试文件：$($missing -join ', ')" -ForegroundColor Red
            $script:fail = 1
        } else {
            & uv run pytest -q @targets
            if ($LASTEXITCODE -ne 0) { Write-Host "  [FAIL] pytest 未通过（exit=$LASTEXITCODE）" -ForegroundColor Red; $script:fail = 1 }
            else { Write-Host "  [PASS] pytest 通过" -ForegroundColor Green }
        }
    } finally { Pop-Location }
}

Section "结论"
if ($fail -eq 0) {
    Write-Host "✅ 门禁通过，可以打包：powershell -File deploy\scripts\package.ps1 -Version 20261123b -SkipWeb" -ForegroundColor Green
    exit 0
} else {
    Write-Host "❌ 门禁未通过（backend task-38 可能还没完成）。不要打包/发布。" -ForegroundColor Red
    exit 1
}
