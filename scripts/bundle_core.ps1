# aiflow core bundle (C3, Windows): source + docs + install/uninstall scripts.
# Usage: scripts\bundle_core.ps1 [-RepoRoot DIR] [-Out DIR] [-Format zip]
#                                 [-Version V] [-AllowDirty]
param(
    [string]$RepoRoot = "",
    [string]$Out = "",
    [string]$Format = "zip",
    [string]$Version = "",
    [switch]$AllowDirty
)
$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "zip_util.ps1")
if (!$RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..")).Path }
$RepoRoot = (Resolve-Path $RepoRoot).Path

$pyproject = Join-Path $RepoRoot "pyproject.toml"
if (!(Test-Path $pyproject)) {
    Write-Host "ERROR: pyproject.toml not found under $RepoRoot" -ForegroundColor Red
    exit 1
}
if ($Format -ne "zip") {
    Write-Host "ERROR: Windows bundle format must be zip" -ForegroundColor Red
    exit 2
}
if (!$Out) { $Out = Join-Path $RepoRoot "dist" }
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Out = (Resolve-Path $Out).Path

if (!$Version) {
    $m = Select-String -Path $pyproject -Pattern '^\s*version\s*=\s*"([^"]+)"' | Select-Object -First 1
    if ($m) { $Version = $m.Matches[0].Groups[1].Value }
}
if (!$Version) {
    Write-Host "ERROR: cannot determine version" -ForegroundColor Red
    exit 1
}

if (!$AllowDirty) {
    $dirty = & git -C $RepoRoot status --porcelain
    if ($LASTEXITCODE -eq 0 -and $dirty) {
        Write-Host "ERROR: working tree is dirty; commit first or pass -AllowDirty" -ForegroundColor Red
        exit 1
    }
}

$tmp = Join-Path $env:TEMP ("aiflow-core-" + [guid]::NewGuid().ToString("N"))
$stage = Join-Path $tmp ("aiflow-" + $Version)
New-Item -ItemType Directory -Force -Path $stage | Out-Null
try {
    $files = & git -C $RepoRoot ls-files --cached --others --exclude-standard
    if ($LASTEXITCODE -ne 0) {
        $files = Get-ChildItem -Path $RepoRoot -Recurse -File |
            ForEach-Object { $_.FullName.Substring($RepoRoot.Length + 1) }
    }
    $copied = 0
    foreach ($relRaw in $files) {
        $rel = ($relRaw -replace '\\', '/') -replace '^\./', ''
        if ($rel -match '^(data|dist|rag|vault|\.git|\.venv|\.pytest_cache|\.claude)/') { continue }
        if ($rel -match '(^|/)__pycache__/') { continue }
        if ($rel -match '(^|/)[^/]+\.egg-info/') { continue }
        if ($rel -match '^wheels/' -and $rel -ne 'wheels/.gitkeep') { continue }
        $src = Join-Path $RepoRoot $rel
        if (!(Test-Path $src -PathType Leaf)) { continue }
        $dst = Join-Path $stage $rel
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
        Copy-Item -Force $src $dst
        $copied++
    }

    Set-Content -Path (Join-Path $stage "VERSION") -Value $Version -NoNewline
    $py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (!(Test-Path $py)) { $py = "python" }
    & $py (Join-Path $ScriptDir "bundle_meta.py") write --out (Join-Path $stage "BUNDLE.json") `
        --kind core --version $Version --repo $RepoRoot | Out-Null
    & $py (Join-Path $ScriptDir "bundle_meta.py") sha256 --dir $stage `
        --out (Join-Path $stage "SHA256SUMS") | Out-Null

    $archive = Join-Path $Out ("aiflow-" + $Version + "-core.zip")
    Remove-Item -Force -ErrorAction SilentlyContinue $archive, ($archive + ".sha256")
    New-AiflowZipArchive -Path $stage -DestinationPath $archive -Force
    $hash = (Get-FileHash -Algorithm SHA256 $archive).Hash.ToLower()
    Set-Content -Path ($archive + ".sha256") -Value ($hash + "  " + (Split-Path -Leaf $archive))

    Write-Host "[bundle-core] version=$Version files=$copied"
    Write-Host "[bundle-core] archive=$archive"
    Write-Host "[bundle-core] sidecar=$archive.sha256"
} finally {
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $tmp
}