# aiflow 测试入口（Windows）：fast = 日常；full = 合并/发布前。
# 默认使用仓库根 .\runtime（绿色纯净版开发运行时，含 pytest）。
# 用法: .\scripts\test.ps1 [fast|full] [pytest args...]
param(
    [ValidateSet("fast", "full")]
    [string]$Mode = "fast",
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$py = $env:AIFLOW_PYTHON
if (-not $py) {
    $devRuntime = Join-Path $Root "runtime"
    $devPython = Join-Path $devRuntime "python\python.exe"
    if (-not (Test-Path $devPython)) {
        Write-Error "未找到绿色纯净版开发运行时: $devPython；先构建或解压发布包到 .\runtime"
        exit 2
    }
    $env:AIFLOW_DEV_REPO = $Root
    $env:PYTHONPATH = (Join-Path $devRuntime "pylib")
    $env:PATH = "$devRuntime;$env:PATH"
    $py = $devPython
}

if ($Mode -eq "fast") {
    & $py -m pytest -q -m "not slow" @Rest
} else {
    & $py -m pytest -q @Rest
}
exit $LASTEXITCODE