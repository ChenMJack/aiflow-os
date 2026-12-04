# aiflow Windows acceptance（绿色纯净版）
# 一条命令验收：pytest -> 准备 green-pure runtime -> 隔离 USERPROFILE/HOME
# -> serve --check(10 tools) -> 可选 RAG -> setup/uninstall -> 真实配置未变。
# 用法:
#   .\scripts\accept_windows.ps1
#   .\scripts\accept_windows.ps1 -RuntimeZip C:\path\aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip
#   .\scripts\accept_windows.ps1 -SkipTests -KeepTemp
#   .\scripts\accept_windows.ps1 -WithRag -RagAddon C:\path\rag-addon.zip -RagModel C:\path\models-bge-m3.tar.gz
param(
    [string]$RepoRoot = "",
    [string]$RuntimeZip = "",
    [switch]$WithRag,
    [string]$RagAddon = "",
    [string]$RagModel = "",
    [switch]$SkipEmbed,
    [switch]$SkipTests,
    [switch]$KeepTemp
)
$ErrorActionPreference = "Stop"

$script:TempDir = ""

function Fail([string]$msg) {
    Write-Host "RESULT: FAIL - $msg" -ForegroundColor Red
    if ($script:TempDir) {
        Write-Host "temp kept for inspection: $script:TempDir" -ForegroundColor Yellow
    }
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
if ($LASTEXITCODE -ne 0) {
    Fail "git not available"
}
if ($dirty) {
    Fail "working tree is dirty; commit or stash first:`n$dirty"
}
$head = (& git rev-parse --short HEAD).Trim()
Write-Host "=== aiflow Windows acceptance (green-pure) ===" -ForegroundColor Green
Write-Host "repo: $RepoRoot"
Write-Host "HEAD: $head"

$devRuntime = Join-Path $RepoRoot "runtime"
$devPython = Join-Path $devRuntime "python\python.exe"
if (!$SkipTests -and !(Test-Path $devPython)) {
    Fail "pytest needs .\runtime\python\python.exe; build/extract green-pure dev runtime or pass -SkipTests"
}

# 1) tests
if (!$SkipTests) {
    Step "1/7" "scripts\test.ps1 full (green-pure dev runtime)"
    & (Join-Path $RepoRoot "scripts\test.ps1") full
    if ($LASTEXITCODE -ne 0) {
        Fail "tests failed"
    }
} else {
    Step "1/7" "tests skipped (-SkipTests)"
}

# 2) prepare an isolated copy of the green-pure runtime
$script:TempDir = Join-Path $env:TEMP ("aiflow-accept-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Force -Path $script:TempDir | Out-Null
$installDir = Join-Path $script:TempDir "runtime"
Step "2/7" "preparing green-pure runtime in $installDir"
if ($RuntimeZip) {
    if (!(Test-Path $RuntimeZip)) {
        Fail "RuntimeZip not found: $RuntimeZip"
    }
    $extractDir = Join-Path $script:TempDir "pkg"
    Expand-Archive -Path $RuntimeZip -DestinationPath $extractDir -Force
    $extractedRuntime = Join-Path $extractDir "runtime"
    if (!(Test-Path $extractedRuntime)) {
        Fail "RuntimeZip must contain runtime/ (green-pure layout)"
    }
    Move-Item -Path $extractedRuntime -Destination $installDir
} else {
    if (!(Test-Path $devRuntime)) {
        Fail "missing .\runtime; pass -RuntimeZip or build/extract green-pure dev runtime"
    }
    New-Item -ItemType Directory -Force -Path $installDir | Out-Null
    Copy-Item -Path (Join-Path $devRuntime "*") -Destination $installDir -Recurse -Force
}
$aiflowCmd = Join-Path $installDir "aiflow.cmd"
if (!(Test-Path $aiflowCmd)) {
    Fail "aiflow.cmd missing in runtime"
}
$runtimePython = Join-Path $installDir "python\python.exe"
$runtimePylib = Join-Path $installDir "pylib"
$runtimeApp = Join-Path $installDir "app"
$env:PYTHONPATH = "$runtimeApp;$runtimePylib"

# 3) isolated HOME/USERPROFILE
$realUserProfile = $env:USERPROFILE
$realHome = $env:HOME
$realPyPath = $env:PYTHONPATH
$realClaude = Join-Path $realUserProfile ".claude.json"
$realBefore = if (Test-Path $realClaude) { (Get-FileHash -Path $realClaude -Algorithm SHA256).Hash } else { "" }
$env:USERPROFILE = Join-Path $script:TempDir "home"
$env:HOME = $env:USERPROFILE
New-Item -ItemType Directory -Force -Path $env:USERPROFILE | Out-Null

try {
    Push-Location $installDir

    Step "3/7" "aiflow --version + serve --check (expect 10 tools)"
    & $aiflowCmd --version
    $check = (& $aiflowCmd serve --check) -join "`n"
    Write-Host $check
    if ($check -notmatch "10 tool") {
        Pop-Location
        Fail "serve --check did not report 10 tools"
    }

    if ($WithRag) {
        Step "4/7" "RAG addon + model + CPU torch + embed"
        if (!$RagAddon) {
            Pop-Location
            Fail "-WithRag requires -RagAddon <zip/tar.gz>"
        }
        $addonArgs = @("runtime", "add-rag", "--from", $RagAddon, "--yes")
        if ($RagModel) { $addonArgs += @("--model-from", $RagModel) }
        & $aiflowCmd @addonArgs
        if ($LASTEXITCODE -ne 0) {
            Pop-Location
            Fail "runtime add-rag failed"
        }
        $torchVer = (& $runtimePython -c 'import torch; print(torch.__version__)').Trim()
        Write-Host "torch: $torchVer"
        if ($torchVer -notmatch "\+cpu") {
            Pop-Location
            Fail "torch is not CPU build: $torchVer"
        }
        $nv = & $runtimePython -m pip list 2>$null | Select-String -Pattern '^(nvidia|triton)'
        if ($nv) {
            Pop-Location
            Fail "CUDA packages present in RAG install: $nv"
        }
        if (!$SkipEmbed) {
            $dim = ("hello" | & $runtimePython -c 'from aiflow.cognition.rag.embedder import embed_texts; print(len(embed_texts([input()])[0]))').Trim()
            Write-Host "embedding_dim: $dim"
            if ($dim -ne "1024") {
                Pop-Location
                Fail "unexpected embedding dimension: $dim"
            }
        } else {
            Write-Host "[skip] embed check (-SkipEmbed)"
        }
    } else {
        Step "4/7" "RAG skipped"
    }

    Step "5/7" "setup --install-cc-skills (isolated profile)"
    & $aiflowCmd setup --install-cc-skills
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Fail "setup --install-cc-skills failed"
    }

    Step "6/7" "uninstall dry-run + -Yes (isolated profile)"
    $userSkill = Join-Path $env:USERPROFILE ".claude\skills\user-skill"
    New-Item -ItemType Directory -Force -Path $userSkill | Out-Null
    Set-Content -Path (Join-Path $userSkill "SKILL.md") -Value "keep me"

    $uninstaller = Join-Path $installDir "scripts\uninstall.ps1"
    if (!(Test-Path $uninstaller)) {
        Pop-Location
        Fail "scripts\uninstall.ps1 missing in runtime app"
    }
    & $uninstaller -Aiflow $aiflowCmd
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Fail "uninstall dry-run failed"
    }
    & $uninstaller -Aiflow $aiflowCmd -Yes
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Fail "uninstall -Yes failed"
    }

    $tempClaude = Join-Path $env:USERPROFILE ".claude.json"
    if (Test-Path $tempClaude) {
        $data = Get-Content -Path $tempClaude -Raw | ConvertFrom-Json
        if ($data.mcpServers -and $data.mcpServers.aiflow) {
            Pop-Location
            Fail "aiflow MCP entry still present after uninstall"
        }
    }
    if (!(Test-Path (Join-Path $userSkill "SKILL.md"))) {
        Pop-Location
        Fail "user skill was removed by uninstall"
    }
    if (Test-Path (Join-Path $env:USERPROFILE ".claude\skills\aiflow-onboarding")) {
        Pop-Location
        Fail "aiflow skill still present after uninstall"
    }

    Step "7/7" "checking real ~/.claude.json and repo cleanliness"
    $realAfter = if (Test-Path $realClaude) { (Get-FileHash -Path $realClaude -Algorithm SHA256).Hash } else { "" }
    if ($realAfter -ne $realBefore) {
        Pop-Location
        Fail "real ~/.claude.json changed (expected untouched)"
    }
    Pop-Location
} finally {
    $env:USERPROFILE = $realUserProfile
    $env:HOME = $realHome
    $env:PYTHONPATH = $realPyPath
    Set-Location $RepoRoot
}

$dirtyAfter = & git status --porcelain
if ($dirtyAfter) {
    Fail "repo not clean after acceptance (dist/ should be ignored):`n$dirtyAfter"
}

Write-Host ""
Write-Host "RESULT: PASS" -ForegroundColor Green
Write-Host "HEAD: $head"
Write-Host "temp: $script:TempDir"

if (!$KeepTemp) {
    $prefix = Join-Path $env:TEMP "aiflow-accept-"
    if ($script:TempDir.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -Path $script:TempDir -Recurse -Force
        Write-Host "temp removed (use -KeepTemp to keep)"
    }
}
exit 0