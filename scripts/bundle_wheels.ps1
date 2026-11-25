# aiflow wheels bundle (C3, Windows): wheels + BUNDLE.json + SHA256SUMS.
# Usage: scripts\bundle_wheels.ps1 [-RepoRoot DIR] [-Out DIR] [-Os windows]
#   [-Arch x86_64] [-PythonVersion 3.10] [-Extras core,dev] [-WithRag]
#   [-FromDir DIR] [-RagFromDir DIR] [-DryRun] [-NoVerify]
param(
    [string]$RepoRoot = "",
    [string]$Out = "",
    [string]$Os = "",
    [string]$Arch = "x86_64",
    [string]$PythonVersion = "",
    # Accept both -Extras core,dev (array) and -Extras "core,dev" (string).
    [string[]]$Extras = @("core", "dev"),
    [switch]$WithRag,
    [switch]$CpuTorch,
    [string]$TorchVersion = "",
    [string]$FromDir = "",
    [string]$RagFromDir = "",
    [switch]$DryRun,
    [switch]$NoVerify
)
$ErrorActionPreference = "Stop"
$Extras = $Extras -join ","
if ($RagFromDir) { $WithRag = $true }
if ($CpuTorch -and !$WithRag) {
    Write-Host "ERROR: -CpuTorch requires -WithRag" -ForegroundColor Red
    exit 2
}
$ragSuffix = ""
if ($WithRag) {
    $ragSuffix = "-rag"
    if ($CpuTorch) { $ragSuffix = "-rag-cpu" }
}
$bundleKind = if ($WithRag) { "rag" } else { "wheels" }
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $ScriptDir "zip_util.ps1")
if (!$RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..")).Path }
$RepoRoot = (Resolve-Path $RepoRoot).Path

$pyproject = Join-Path $RepoRoot "pyproject.toml"
if (!(Test-Path $pyproject)) {
    Write-Host "ERROR: pyproject.toml not found under $RepoRoot" -ForegroundColor Red
    exit 1
}
$m = Select-String -Path $pyproject -Pattern '^\s*version\s*=\s*"([^"]+)"' | Select-Object -First 1
if (!$m) { Write-Host "ERROR: cannot determine version" -ForegroundColor Red; exit 1 }
$Version = $m.Matches[0].Groups[1].Value

$currentOs = if ($env:OS -eq "Windows_NT") { "windows" } else { "linux" }
if (!$Os) { $Os = $currentOs }
if ($Os -eq "win") { $Os = "windows" }
if ($Os -ne "windows" -and $Os -ne $currentOs) {
    Write-Host "ERROR: cross-building for $Os from $currentOs is not supported" -ForegroundColor Red
    exit 1
}

switch ($Arch) {
    "amd64" { $Arch = "x86_64" }
    "x64" { $Arch = "x86_64" }
    "arm64" { $Arch = "aarch64" }
}

$py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (!(Test-Path $py)) { $py = "python" }
if (!$PythonVersion) {
    # PS 5.1 drops embedded double quotes when passing to a native exe; avoid them.
    $pyFull = (& $py -c 'import sys; print(sys.version.split()[0])').Trim()
    if ($LASTEXITCODE -ne 0 -or !$pyFull) {
        Write-Host "ERROR: cannot determine Python version from $py" -ForegroundColor Red
        exit 1
    }
    $pyParts = $pyFull -split '\.'
    if ($pyParts.Count -lt 2) {
        Write-Host "ERROR: cannot parse Python version: $pyFull" -ForegroundColor Red
        exit 1
    }
    $PythonVersion = "$($pyParts[0]).$($pyParts[1])"
}
$pyParts = $PythonVersion -split '\.'
if ($pyParts.Count -lt 2) {
    Write-Host "ERROR: invalid PythonVersion: $PythonVersion" -ForegroundColor Red
    exit 1
}
$PythonVersion = "$($pyParts[0]).$($pyParts[1])"

if ($CpuTorch -and !$TorchVersion) {
    $TorchVersion = (& $py -c 'import torch; print(torch.__version__.split(chr(43))[0])' 2>$null).Trim()
}
if ($CpuTorch -and !$TorchVersion) {
    Write-Host "ERROR: -CpuTorch requires -TorchVersion (or an installed torch)" -ForegroundColor Red
    exit 2
}
$pyverNodot = $PythonVersion -replace '\.', ''

if (!$Out) { $Out = Join-Path $RepoRoot "dist" }
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Out = (Resolve-Path $Out).Path

$tmp = Join-Path $env:TEMP ("aiflow-wheels-" + [guid]::NewGuid().ToString("N"))
$bundleRoot = Join-Path $tmp "bundle"
$wheels = Join-Path $bundleRoot "wheels"
$ragWheels = Join-Path $wheels "rag\wheels"
New-Item -ItemType Directory -Force -Path $wheels | Out-Null
$torchConstraint = ""
if ($CpuTorch) {
    $torchConstraint = Join-Path $tmp "torch-cpu-constraints.txt"
    Set-Content -Path $torchConstraint -Value ("torch==" + $TorchVersion + "+cpu")
}
try {
    $pipBase = @("-m", "pip", "download", "--dest", $wheels, "--only-binary=:all:")
    if ($Os -ne $currentOs) {
        $platform = if ($Arch -eq "aarch64") { "win_arm64" } else { "win_amd64" }
        $pipBase += @("--platform", $platform, "--python-version", $pyverNodot, "--implementation", "cp")
    }

    if ($FromDir) {
        $FromDir = (Resolve-Path $FromDir).Path
        $whls = @(Get-ChildItem -Path $FromDir -Filter *.whl -File)
        if ($whls.Count -eq 0) {
            Write-Host "ERROR: no *.whl found in -FromDir: $FromDir" -ForegroundColor Red
            exit 1
        }
        $whls | ForEach-Object { Copy-Item -Force $_.FullName $wheels }
        Write-Host "[bundle-wheels] packed $($whls.Count) wheel(s) from $FromDir"
        if ($RagFromDir) {
            New-Item -ItemType Directory -Force -Path $ragWheels | Out-Null
            $rwhls = @(Get-ChildItem -Path (Resolve-Path $RagFromDir).Path -Filter *.whl -File)
            $rwhls | ForEach-Object { Copy-Item -Force $_.FullName $ragWheels }
            Write-Host "[bundle-wheels] packed $($rwhls.Count) RAG wheel(s)"
        }
    } else {
        if ($DryRun) {
            Write-Host "[plan] $py $($pipBase -join ' ') `".[$Extras]`""
            Write-Host "[plan] $py $($pipBase -join ' ') pip setuptools wheel"
        } else {
            & $py @pipBase ".[$Extras]"
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            & $py @pipBase pip setuptools wheel
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
        if ($WithRag) {
            New-Item -ItemType Directory -Force -Path $ragWheels | Out-Null
            $ragBase = @("-m", "pip", "download", "--dest", $ragWheels, "--only-binary=:all:")
            if ($Os -ne $currentOs) { $ragBase += @("--platform", $platform, "--python-version", $pyverNodot, "--implementation", "cp") }
            if ($CpuTorch) { $ragBase += @("--extra-index-url", "https://download.pytorch.org/whl/cpu", "--constraint", $torchConstraint) }
            if ($DryRun) {
                Write-Host "[plan] $py $($ragBase -join ' ') `".[rag]`""
            } else {
                & $py @ragBase ".[rag]"
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            }
        }
    }

    if ($WithRag -and !$DryRun) {
        $model = Join-Path $RepoRoot "data\models\bge-m3"
        if (Test-Path $model) {
            $dst = Join-Path $wheels "rag\models"
            New-Item -ItemType Directory -Force -Path $dst | Out-Null
            Copy-Item -Recurse -Force $model $dst
            Write-Host "[bundle-wheels] included model: data\models\bge-m3"
        }
    }

    $archive = Join-Path $Out ("aiflow-" + $Version + "-wheels-" + $Os + "-" + $Arch + "-cp" + $pyverNodot + $ragSuffix + ".zip")
    if ($DryRun) {
        Write-Host "[plan] archive=$archive"
        exit 0
    }

    $pipVersion = ""
    if (!$FromDir) {
        $pipVersion = ((& $py -m pip --version) -split '\s+')[1]
    }
    $metaArgs = @(
        (Join-Path $ScriptDir "bundle_meta.py"), "write",
        "--out", (Join-Path $wheels "BUNDLE.json"),
        "--kind", $bundleKind, "--version", $Version, "--repo", $RepoRoot,
        "--os", $Os, "--arch", $Arch, "--python-version", $PythonVersion,
        "--extras", $Extras, "--wheels-dir", $wheels
    )
    # PS 5.1 drops empty-string arguments to native exes; omit instead of passing "".
    if ($pipVersion) { $metaArgs += @("--pip-version", $pipVersion) }
    if ($WithRag) { $metaArgs += "--with-rag" }
    if ($CpuTorch) { $metaArgs += "--cpu-torch" }
    & $py @metaArgs | Out-Null
    if ($LASTEXITCODE -ne 0 -or !(Test-Path (Join-Path $wheels "BUNDLE.json"))) {
        Write-Host "ERROR: bundle_meta.py write failed" -ForegroundColor Red
        exit 1
    }

    $manifest = Get-ChildItem -Path $wheels -Recurse -File -Filter *.whl |
        ForEach-Object { $_.FullName.Substring($wheels.Length + 1) } | Sort-Object
    Set-Content -Path (Join-Path $wheels "MANIFEST.txt") -Value $manifest
    & $py (Join-Path $ScriptDir "bundle_meta.py") sha256 --dir $wheels `
        --out (Join-Path $wheels "SHA256SUMS") | Out-Null
    if ($LASTEXITCODE -ne 0 -or !(Test-Path (Join-Path $wheels "SHA256SUMS"))) {
        Write-Host "ERROR: bundle_meta.py sha256 failed" -ForegroundColor Red
        exit 1
    }

    Remove-Item -Force -ErrorAction SilentlyContinue $archive, ($archive + ".sha256")
    New-AiflowZipArchive -Path $wheels -DestinationPath $archive -Force
    $hash = (Get-FileHash -Algorithm SHA256 $archive).Hash.ToLower()
    Set-Content -Path ($archive + ".sha256") -Value ($hash + "  " + (Split-Path -Leaf $archive))

    if (!$NoVerify -and !$FromDir -and !$WithRag -and $Os -eq $currentOs) {
        $venv = Join-Path $tmp "verify-venv"
        & $py -m venv $venv
        $venvPy = Join-Path $venv "Scripts\python.exe"
        if (!(Test-Path $venvPy)) { $venvPy = Join-Path $venv "bin\python" }
        $env:PIP_CACHE_DIR = Join-Path $tmp "pip-cache"
        & $venvPy -m pip install --quiet --no-index --find-links $wheels -e ".[$Extras]"
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $venvPy -m aiflow.cli --version
        $check = & $venvPy -m aiflow.cli serve --check
        Write-Host $check
        if ($check -notmatch "10 tool") {
            Write-Host "ERROR: verification failed: expected 10 MCP tools" -ForegroundColor Red
            exit 1
        }
    }

    Write-Host "[bundle-wheels] archive=$archive"
    Write-Host "[bundle-wheels] sidecar=$archive.sha256"
} finally {
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $tmp
}