# 重建 Windows 绿色纯净版发布包：构建 dev runtime -> 全量测试 -> 发布 zip -> 验收。
# 不上传；完成后把 zip 和 .sha256 拷到 Linux，用 gh release upload 更新 release。
# 用法:
#   .\scripts\rebuild_windows_release.ps1
#   .\scripts\rebuild_windows_release.ps1 -SkipTests
#   .\scripts\rebuild_windows_release.ps1 -WithRag -RagTorchVersion 2.14.1 -RagModel C:\path\models-bge-m3.tar.gz
#   .\scripts\rebuild_windows_release.ps1 -KeepOldRuntime
param(
    [string]$RepoRoot = "",
    [switch]$SkipTests,
    [switch]$WithRag,
    [string]$RagTorchVersion = "",
    [string]$RagModel = "",
    [switch]$KeepOldRuntime
)
$ErrorActionPreference = "Stop"

function Fail([string]$msg) {
    Write-Host "RESULT: FAIL - $msg" -ForegroundColor Red
    exit 1
}

function Step([string]$n, [string]$msg) {
    Write-Host "[$n] $msg" -ForegroundColor Cyan
}

if ($env:OS -ne "Windows_NT") {
    Fail "this script must run on Windows"
}
if (!$RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}
$RepoRoot = (Resolve-Path $RepoRoot).Path
Set-Location $RepoRoot

$dirty = & git status --porcelain
if ($LASTEXITCODE -ne 0) { Fail "git not available" }
if ($dirty) { Fail "working tree is dirty; commit/stash first:`n$dirty" }
$head = (& git rev-parse --short HEAD).Trim()
Write-Host "=== rebuild Windows green-pure ===" -ForegroundColor Green
Write-Host "repo: $RepoRoot"
Write-Host "HEAD: $head"

$py = "python"
$pyVersion = (& $py --version 2>&1).Trim()
if ($LASTEXITCODE -ne 0) { Fail "system Python not found (required for build only)" }
Write-Host "python: $pyVersion"

if (Test-Path runtime) {
    if ($KeepOldRuntime) {
        Write-Host "keeping existing runtime (requested)"
    } else {
        $bak = "runtime.bak-" + (Get-Date -Format "yyyyMMdd-HHmmss")
        Move-Item runtime $bak
        Write-Host "old runtime moved to $bak"
    }
}

Step "1/5" "build dev runtime (pytest included)"
& $py scripts\bundle_runtime.py --os windows --dev --unpack-to runtime
if ($LASTEXITCODE -ne 0) { Fail "dev runtime build failed" }
& .\runtime\aiflow.cmd --version
if ($LASTEXITCODE -ne 0) { Fail "runtime smoke failed" }

if (!$SkipTests) {
    Step "2/5" "full tests"
    & .\scripts\test.ps1 full
    if ($LASTEXITCODE -ne 0) { Fail "tests failed" }
} else {
    Step "2/5" "tests skipped (-SkipTests)"
}

Step "3/5" "build release zip"
$buildRaw = & $py scripts\bundle_runtime.py --os windows --out dist 2>&1
if ($LASTEXITCODE -ne 0) { Fail "release build failed: $buildRaw" }
$build = $buildRaw | Select-Object -Last 1 | ConvertFrom-Json
if (!$build.ok) { Fail "release build failed: $buildRaw" }
$zip = $build.manifest.archive
$sha = $build.manifest.archive_sha256
if (!(Test-Path $zip)) { Fail "zip not found: $zip" }
Write-Host "zip: $zip"
Write-Host "sha256: $sha"

if ($WithRag) {
    Step "4/5" "build Windows RAG addon"
    if (!$RagTorchVersion) { Fail "-WithRag requires -RagTorchVersion (e.g. 2.14.1)" }
    $ragRaw = & $py scripts\bundle_rag_addon.py --repo-root . --os windows --torch-version $RagTorchVersion --out dist 2>&1
    if ($LASTEXITCODE -ne 0) { Fail "RAG addon build failed: $ragRaw" }
    $rag = Get-ChildItem -Path dist -Filter "aiflow-*-rag-addon-windows-*-cpu.tar.gz" -File |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (!$rag) { Fail "RAG addon archive not found under dist" }
    Write-Host "addon: $($rag.FullName)"
    Step "4b/5" "acceptance with RAG"
    if ($RagModel) {
        & .\scripts\accept_windows.ps1 -RuntimeZip $zip -SkipTests -WithRag `
            -RagAddon $rag.FullName -RagModel $RagModel
    } else {
        & .\scripts\accept_windows.ps1 -RuntimeZip $zip -SkipTests -WithRag `
            -RagAddon $rag.FullName
    }
    if ($LASTEXITCODE -ne 0) { Fail "acceptance (RAG) failed" }
} else {
    Step "4/5" "acceptance (no RAG)"
    & .\scripts\accept_windows.ps1 -RuntimeZip $zip -SkipTests
    if ($LASTEXITCODE -ne 0) { Fail "acceptance failed" }
}

Step "5/5" "summary"
Write-Host ""
Write-Host "RESULT: PASS" -ForegroundColor Green
Write-Host "HEAD: $head"
Write-Host "zip: $zip"
Write-Host "sha256: $sha"
Write-Host ""
Write-Host "下一步（Linux 上传）："
Write-Host "  scp / copy the zip + .sha256 to ~/aiflow/dist/"
Write-Host "  cd ~/aiflow/dist && sha256sum aiflow-*-green-pure-windows-*.zip > <zip>.sha256"
Write-Host "  重新生成 5 行 SHA256SUMS，然后："
Write-Host "  gh release upload v0.1.0 <zip> <zip>.sha256 SHA256SUMS --clobber"
exit 0