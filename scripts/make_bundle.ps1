# aiflow one-command bundle set (Windows): core + windows wheels + optional RAG CPU.
# Usage: .\scripts\make_bundle.ps1 [-Out dist] [-NoRag] [-RagCuda] [-NoVerify]
#                                  [-TorchVersion 2.14.1]
param(
    [string]$Out = "dist",
    [switch]$NoRag,
    [switch]$RagCuda,
    [switch]$NoVerify,
    [string]$TorchVersion = ""
)
$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..")).Path
$pyproject = Join-Path $RepoRoot "pyproject.toml"
if (!(Test-Path $pyproject)) {
    Write-Host "ERROR: pyproject.toml not found under $RepoRoot" -ForegroundColor Red
    exit 1
}

$version = (Select-String -Path $pyproject -Pattern '^\s*version\s*=\s*"([^"]+)"' |
    Select-Object -First 1).Matches[0].Groups[1].Value
if (!$version) {
    Write-Host "ERROR: cannot determine version" -ForegroundColor Red
    exit 1
}

$py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (!(Test-Path $py)) { $py = "python" }
$pyver = (& $py -c 'import sys; print(str(sys.version_info.major)+chr(46)+str(sys.version_info.minor))').Trim()
if ($LASTEXITCODE -ne 0 -or !$pyver) {
    Write-Host "ERROR: cannot determine Python version" -ForegroundColor Red
    exit 1
}

switch ($env:PROCESSOR_ARCHITECTURE) {
    "AMD64" { $arch = "x86_64" }
    "ARM64" { $arch = "aarch64" }
    "x86" { $arch = "x86" }
    default { $arch = "x86_64" }
}

New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Out = (Resolve-Path $Out).Path

Write-Host "=== aiflow make_bundle: version=$version os=windows python=$pyver out=$Out ===" -ForegroundColor Green

& (Join-Path $ScriptDir "bundle_core.ps1") -RepoRoot $RepoRoot -Out $Out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$wheelArgs = @{
    RepoRoot = $RepoRoot
    Os = "windows"
    PythonVersion = $pyver
    Extras = "core,dev"
    Out = $Out
}
if ($NoVerify) { $wheelArgs["NoVerify"] = $true }
& (Join-Path $ScriptDir "bundle_wheels.ps1") @wheelArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$ragBuilt = $false
if (!$NoRag) {
    $model = Join-Path $RepoRoot "data\models\bge-m3"
    if (Test-Path $model) {
        $ragArgs = $wheelArgs.Clone()
        $ragArgs["WithRag"] = $true
        if (!$RagCuda) {
            $ragArgs["CpuTorch"] = $true
            if ($TorchVersion) { $ragArgs["TorchVersion"] = $TorchVersion }
        }
        & (Join-Path $ScriptDir "bundle_wheels.ps1") @ragArgs
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        $ragBuilt = $true
    } else {
        Write-Host "[make_bundle] warning: data\models\bge-m3 not found; skipping RAG pack" -ForegroundColor Yellow
    }
}

$archives = @(Get-ChildItem -Path $Out -File | Where-Object { $_.Name -match '\.(zip|tar\.gz)$' } | Sort-Object Name)
$lines = foreach ($f in $archives) {
    $h = (Get-FileHash -Path $f.FullName -Algorithm SHA256).Hash.ToLower()
    "$h  $($f.Name)"
}
Set-Content -Path (Join-Path $Out "SHA256SUMS") -Value $lines

$deploy = @(
    "aiflow $version offline bundles",
    "platform: windows $arch, python $pyver",
    "built_at: $((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))",
    "",
    "Files:",
    ($archives | ForEach-Object { "  " + $_.Name }),
    "",
    "Windows install:",
    "  Expand-Archive aiflow-$version-core.zip -DestinationPath C:\aiflow",
    "  Expand-Archive aiflow-$version-wheels-windows-$arch-*.zip -DestinationPath C:\aiflow\aiflow-$version"
)
if ($ragBuilt) {
    $deploy += "  Expand-Archive aiflow-$version-wheels-windows-$arch-*-rag-*.zip -DestinationPath C:\aiflow\aiflow-$version"
}
$deploy += "  cd C:\aiflow\aiflow-$version"
if ($ragBuilt) {
    $deploy += "  .\install.ps1 -Offline -WithRag"
} else {
    $deploy += "  .\install.ps1 -Offline"
}
$deploy += "  # then run aiflow setup in the first CC conversation"
Set-Content -Path (Join-Path $Out "DEPLOY.txt") -Value $deploy

Write-Host "=== done ===" -ForegroundColor Green
Write-Host "out: $Out"
$archives | ForEach-Object { Write-Host ("  {0}  {1:N1} MB" -f $_.Name, ($_.Length / 1MB)) }
Write-Host "manifest: $Out\SHA256SUMS, $Out\DEPLOY.txt"