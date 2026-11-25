# aiflow Windows acceptance (C3)
# 一条命令验收：pytest -> bundle_core/bundle_wheels -> 解压 -> install.ps1 -Offline
# -> serve --check(10 tools) -> setup/uninstall(隔离 USERPROFILE) -> 真实配置未变。
# 用法:
#   .\scripts\accept_windows.ps1
#   .\scripts\accept_windows.ps1 -WheelsDir C:\path\to\wheels   # 无网时用已有 wheels
#   .\scripts\accept_windows.ps1 -SkipTests -KeepTemp
#   .\scripts\accept_windows.ps1 -WithRag -TorchVersion 2.14.1
param(
    [string]$RepoRoot = "",
    [string]$PythonVersion = "",
    [string]$WheelsDir = "",
    [switch]$WithRag,
    [string]$TorchVersion = "",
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

foreach ($f in @("pyproject.toml", "install.ps1", "scripts\bundle_core.ps1", "scripts\bundle_wheels.ps1")) {
    if (!(Test-Path (Join-Path $RepoRoot $f))) {
        Fail "missing required file: $f"
    }
}

$dirty = & git status --porcelain
if ($LASTEXITCODE -ne 0) {
    Fail "git not available"
}
if ($dirty) {
    Fail "working tree is dirty; commit or stash first:`n$dirty"
}
$head = (& git rev-parse --short HEAD).Trim()
Write-Host "=== aiflow Windows acceptance (C3) ===" -ForegroundColor Green
Write-Host "repo: $RepoRoot"
Write-Host "HEAD: $head"

$venvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$py = if (Test-Path $venvPy) { $venvPy } else { "python" }

# 1) tests
if (!$SkipTests) {
    Step "1/7" "pytest -q (bash-dependent tests skip without Git Bash)"
    & $py -m pytest -q
    if ($LASTEXITCODE -ne 0) {
        Fail "pytest failed"
    }
} else {
    Step "1/7" "pytest skipped (-SkipTests)"
}

# 2) build bundles
if (!$PythonVersion) {
    # PS 5.1 drops embedded double quotes when passing to a native exe; avoid them.
    $pyFull = (& $py -c 'import sys; print(sys.version.split()[0])').Trim()
    if ($LASTEXITCODE -ne 0 -or !$pyFull) {
        Fail "cannot determine Python version from $py"
    }
    $pyParts = $pyFull -split '\.'
    if ($pyParts.Count -lt 2) {
        Fail "cannot parse Python version: $pyFull"
    }
    $PythonVersion = "$($pyParts[0]).$($pyParts[1])"
}
$pyParts = $PythonVersion -split '\.'
if ($pyParts.Count -lt 2) {
    Fail "invalid -PythonVersion: $PythonVersion"
}
$PythonVersion = "$($pyParts[0]).$($pyParts[1])"
$pyverNodot = $PythonVersion -replace '\.', ''
$dist = Join-Path $RepoRoot "dist"
Step "2/7" "building core + windows wheels$(if ($WithRag) { ' + RAG CPU' }) (python $PythonVersion)"
if ($WheelsDir) {
    & (Join-Path $RepoRoot "scripts\bundle_wheels.ps1") -RepoRoot $RepoRoot -FromDir $WheelsDir -PythonVersion $PythonVersion -NoVerify -Out $dist
} else {
    & (Join-Path $RepoRoot "scripts\bundle_wheels.ps1") -RepoRoot $RepoRoot -Os windows -PythonVersion $PythonVersion -Extras "core,dev" -Out $dist
}
if ($LASTEXITCODE -ne 0) {
    Fail "bundle_wheels.ps1 failed"
}
if ($WithRag) {
    if ($WheelsDir) {
        Fail "-WithRag does not support -WheelsDir; run online or produce the RAG zip manually"
    }
    $model = Join-Path $RepoRoot "data\models\bge-m3"
    if (!(Test-Path $model)) {
        Fail "WithRag requires data\models\bge-m3; copy it from Linux/USB first"
    }
    if (!$TorchVersion) {
        $tv = (& $py -c 'import torch; print(torch.__version__.split(chr(43))[0])' 2>$null).Trim()
        if ($LASTEXITCODE -ne 0 -or !$tv) {
            Fail "WithRag needs -TorchVersion (e.g. 2.14.1) because .venv has no torch"
        }
        $TorchVersion = $tv
    }
    & (Join-Path $RepoRoot "scripts\bundle_wheels.ps1") -RepoRoot $RepoRoot -Os windows -PythonVersion $PythonVersion -Extras "core,dev" -WithRag -CpuTorch -TorchVersion $TorchVersion -Out $dist
    if ($LASTEXITCODE -ne 0) {
        Fail "bundle_wheels.ps1 (RAG) failed"
    }
}
& (Join-Path $RepoRoot "scripts\bundle_core.ps1") -RepoRoot $RepoRoot -Out $dist
if ($LASTEXITCODE -ne 0) {
    Fail "bundle_core.ps1 failed"
}

# 3) extract to isolated temp dir
$ver = (Select-String -Path (Join-Path $RepoRoot "pyproject.toml") -Pattern '^\s*version\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
$coreZip = Join-Path $dist ("aiflow-" + $ver + "-core.zip")
$wheelPattern = "aiflow-" + $ver + "-wheels-windows-*-cp" + $pyverNodot + ".zip"
$wheelCandidates = @(Get-ChildItem -Path $dist -Filter $wheelPattern -File -ErrorAction SilentlyContinue)
if ($wheelCandidates.Count -ne 1) {
    Fail "expected exactly one windows wheels zip matching $wheelPattern, found $($wheelCandidates.Count)"
}
$wheelsZip = $wheelCandidates[0].FullName
if (!(Test-Path $coreZip)) {
    Fail "core zip not found: $coreZip"
}
$ragZip = ""
if ($WithRag) {
    $ragPattern = "aiflow-" + $ver + "-wheels-windows-*-cp" + $pyverNodot + "-rag-cpu.zip"
    $ragCandidates = @(Get-ChildItem -Path $dist -Filter $ragPattern -File -ErrorAction SilentlyContinue)
    if ($ragCandidates.Count -ne 1) {
        Fail "expected exactly one RAG zip matching $ragPattern, found $($ragCandidates.Count)"
    }
    $ragZip = $ragCandidates[0].FullName
}

$script:TempDir = Join-Path $env:TEMP ("aiflow-accept-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Force -Path $script:TempDir | Out-Null
$coreDir = Join-Path $script:TempDir ("aiflow-" + $ver)
Step "3/7" "extracting bundles to $script:TempDir"
Expand-Archive -Path $coreZip -DestinationPath $script:TempDir -Force
Expand-Archive -Path $wheelsZip -DestinationPath $coreDir -Force
if ($WithRag) {
    Expand-Archive -Path $ragZip -DestinationPath $coreDir -Force
}
if (!(Test-Path (Join-Path $coreDir "install.ps1"))) {
    Fail "core extraction failed"
}

# 4-7) install + verify + uninstall with an isolated USERPROFILE
$realUserProfile = $env:USERPROFILE
$realHome = $env:HOME
$realClaude = Join-Path $realUserProfile ".claude.json"
$realBefore = if (Test-Path $realClaude) { (Get-FileHash -Path $realClaude -Algorithm SHA256).Hash } else { "" }
$env:USERPROFILE = Join-Path $script:TempDir "home"
$env:HOME = $env:USERPROFILE
New-Item -ItemType Directory -Force -Path $env:USERPROFILE | Out-Null

try {
    Push-Location $coreDir

    Step "4/7" "install.ps1 -Offline$(if ($WithRag) { ' -WithRag' })"
    $installArgs = @("-Offline")
    if ($WithRag) { $installArgs += "-WithRag" }
    # PS 5.1 array splatting does not bind named switch parameters; pass them explicitly.
    & (Join-Path $coreDir "install.ps1") -Offline:($installArgs -contains "-Offline") -WithRag:($installArgs -contains "-WithRag")
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Fail "install.ps1 failed"
    }

    $aiflowExe = Join-Path $coreDir ".venv\Scripts\aiflow.exe"
    if (!(Test-Path $aiflowExe)) {
        Pop-Location
        Fail "aiflow.exe missing after install"
    }

    Step "5/7" "aiflow --version + serve --check (expect 10 tools)"
    & $aiflowExe --version
    $check = (& $aiflowExe serve --check) -join "`n"
    Write-Host $check
    if ($check -notmatch "10 tool") {
        Pop-Location
        Fail "serve --check did not report 10 tools"
    }

    if ($WithRag) {
        Step "5b/7" "RAG checks: model + torch +cpu + no nvidia + embed"
        $modelFile = Join-Path $coreDir "data\models\bge-m3\model.safetensors"
        if (!(Test-Path $modelFile)) {
            Pop-Location
            Fail "RAG model missing: $modelFile"
        }
        $venvPython = Join-Path $coreDir ".venv\Scripts\python.exe"
        $torchVer = (& $venvPython -c 'import torch; print(torch.__version__)').Trim()
        Write-Host "torch: $torchVer"
        if ($torchVer -notmatch "\+cpu") {
            Pop-Location
            Fail "torch is not CPU build: $torchVer"
        }
        $nv = & $venvPython -m pip list 2>$null | Select-String -Pattern '^(nvidia|triton)'
        if ($nv) {
            Pop-Location
            Fail "CUDA packages present in RAG install: $nv"
        }
        if (!$SkipEmbed) {
            # PS 5.1 strips embedded double quotes from native args; feed text via stdin.
            $dim = ("hello" | & $venvPython -c 'from aiflow.cognition.rag.embedder import embed_texts; print(len(embed_texts([input()])[0]))').Trim()
            Write-Host "embedding_dim: $dim"
            if ($dim -ne "1024") {
                Pop-Location
                Fail "unexpected embedding dimension: $dim"
            }
        } else {
            Write-Host "[skip] embed check (-SkipEmbed)"
        }
    }

    Step "6/7" "seed MCP/skills, then uninstall (isolated profile)"
    & $aiflowExe setup --install-cc-skills
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Fail "setup --install-cc-skills failed"
    }
    $userSkill = Join-Path $env:USERPROFILE ".claude\skills\user-skill"
    New-Item -ItemType Directory -Force -Path $userSkill | Out-Null
    Set-Content -Path (Join-Path $userSkill "SKILL.md") -Value "keep me"

    & (Join-Path $coreDir "scripts\uninstall.ps1") -Aiflow $aiflowExe
    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Fail "uninstall dry-run failed"
    }
    & (Join-Path $coreDir "scripts\uninstall.ps1") -Aiflow $aiflowExe -Yes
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