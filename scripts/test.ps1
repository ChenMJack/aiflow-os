# aiflow 测试入口（Windows）：fast = 日常；full = 合并/发布前。
# 用法: .\scripts\test.ps1 [fast|full] [pytest args...]
param(
    [ValidateSet("fast", "full")]
    [string]$Mode = "fast",
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$py = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }
if ($Mode -eq "fast") {
    & $py -m pytest -q -m "not slow" @Rest
} else {
    & $py -m pytest -q @Rest
}
exit $LASTEXITCODE