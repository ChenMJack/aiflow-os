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
    # 与 aiflow.cmd 保持一致：pywin32 的 pywintypes.py 需要 win32/lib 在
    # PYTHONPATH 上才能通过 pywin32_system32 包定位 DLL（.pth 在 PYTHONPATH 下不生效）。
    $env:PYTHONPATH = @(
        (Join-Path $devRuntime "pylib"),
        (Join-Path $devRuntime "pylib\win32"),
        (Join-Path $devRuntime "pylib\win32\lib")
    ) -join ";"
    $env:PATH = "$(Join-Path $devRuntime "pylib\pywin32_system32");$devRuntime;$env:PATH"
    $py = $devPython
}

if ($Mode -eq "fast") {
    & $py -m pytest -q -m "not slow" @Rest
} else {
    & $py -m pytest -q @Rest
}
exit $LASTEXITCODE