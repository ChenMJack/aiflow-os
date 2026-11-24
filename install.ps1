# aiflow Windows Installer
param(
    [switch]$WithRag,
    [switch]$Offline,
    [string]$Wheels = "wheels",
    [switch]$SkipBundleCheck
)
$ErrorActionPreference = "Stop"

Write-Host "=== aiflow Initialization Started ===" -ForegroundColor Cyan

# 无缓冲输出 / HF 镜像（与 pip 源无关）
$env:HF_ENDPOINT = "https://hf-mirror.com"
$env:PYTHONUNBUFFERED = "1"

# 1. 检查 Python
if (!(Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: Python not found. Please install Python 3.10+" -ForegroundColor Red
    exit 1
}

$offlineArgs = @()
if ($Offline) {
    if (!(Test-Path $Wheels)) {
        Write-Host "ERROR: --Offline requires a wheels directory: $Wheels" -ForegroundColor Red
        exit 1
    }
    $whl = @(Get-ChildItem -Path $Wheels -Filter *.whl -File -ErrorAction SilentlyContinue)
    if ($whl.Count -eq 0) {
        Write-Host "ERROR: --Offline requires *.whl under $Wheels (run scripts/bundle_wheels.sh)" -ForegroundColor Red
        exit 1
    }
    $bundleJson = Join-Path $Wheels "BUNDLE.json"
    if ((Test-Path $bundleJson) -and (!$SkipBundleCheck)) {
        Write-Host "[install] checking bundle compatibility..." -ForegroundColor Cyan
        & python (Join-Path $PSScriptRoot "scripts\bundle_meta.py") check --bundle-dir $Wheels
        if ($LASTEXITCODE -ne 0) {
            Write-Host "ERROR: bundle platform mismatch; use a matching bundle or -SkipBundleCheck" -ForegroundColor Red
            exit 1
        }
    } elseif (!(Test-Path $bundleJson)) {
        Write-Host "[install] warning: no $Wheels\BUNDLE.json; skipping compatibility check (legacy wheels)" -ForegroundColor Yellow
    }
    $offlineArgs = @("--no-index", "--find-links", $Wheels)
    $ragWheels = Join-Path $Wheels "rag\wheels"
    if ($WithRag -and (Test-Path $ragWheels)) {
        $offlineArgs += @("--find-links", $ragWheels)
    }
    Write-Host "[install] offline mode: using $Wheels only (no network)" -ForegroundColor Cyan
} else {
    # 只把镜像/用户源传给本次 pip 调用，不覆盖全局环境
    if ($env:PIP_INDEX_URL) {
        $pipIndex = $env:PIP_INDEX_URL
        Write-Host "[install] Using PIP_INDEX_URL=$pipIndex" -ForegroundColor Cyan
    } else {
        $pipIndex = "https://repo.huaweicloud.com/repository/pypi/simple"
        Write-Host "[install] PIP_INDEX_URL 未设置，本次安装使用华为云镜像加速；如需默认/私有源，请先设置 `$env:PIP_INDEX_URL" -ForegroundColor Cyan
    }
    $offlineArgs = @("-i", $pipIndex)
    try {
        $pipHost = ([System.Uri]$pipIndex).Host
        if ($pipHost) {
            $offlineArgs += @("--trusted-host", $pipHost)
        }
    } catch {
        # 非标准 URL 时只传 -i，不阻断安装
    }
}

# 2. 创建虚拟环境
if (!(Test-Path ".venv")) {
    Write-Host "[1/4] Creating virtual environment .venv..." -ForegroundColor Yellow
    python -m venv .venv
} else {
    Write-Host "[1/4] Reusing existing .venv..." -ForegroundColor Yellow
}

$pythonExe = ".\.venv\Scripts\python.exe"

# pip 缓存只放在工具目录内，不写用户全局缓存
$env:PIP_CACHE_DIR = Join-Path $PWD ".venv\.pip-cache"
if ($Offline -and $WithRag) {
    $env:HF_HUB_OFFLINE = "1"
}

# 3. 升级构建工具
Write-Host "[2/4] Upgrading build tools..." -ForegroundColor Yellow
& $pythonExe -m pip install @offlineArgs --upgrade pip setuptools wheel --progress-bar on

# 4. 安装依赖（默认 core,dev；rag 需 -WithRag 显式启用）
$extras = "core,dev"
if ($WithRag) {
    $extras = "$extras,rag"
}
Write-Host "[3/4] Installing [$extras] dependencies (watch the progress bars)..." -ForegroundColor Yellow
& $pythonExe -m pip install @offlineArgs -e ".[$extras]" --progress-bar on

# 4.5 离线 RAG：把配件包里的 bge-m3 放到工具侧 data\models\
if ($Offline -and $WithRag) {
    $modelSrc = Join-Path $Wheels "rag\models\bge-m3"
    $modelDst = Join-Path $PWD "data\models\bge-m3"
    if ((Test-Path $modelSrc) -and !(Test-Path $modelDst)) {
        Write-Host "[install] copying offline model to $modelDst (this may take a while)" -ForegroundColor Cyan
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $modelDst) | Out-Null
        Copy-Item -Recurse -Force $modelSrc $modelDst
    } elseif (Test-Path $modelSrc) {
        Write-Host "[install] model already present at $modelDst (kept)" -ForegroundColor Cyan
    } else {
        Write-Host "[install] warning: no $modelSrc; aiflow may try online model download" -ForegroundColor Yellow
    }
}

# 5. 验证
Write-Host "[4/4] Verifying installation..." -ForegroundColor Yellow
& $pythonExe -m aiflow.cli --version
& $pythonExe -m aiflow.cli serve --check

Write-Host "=== aiflow Initialization Complete ===" -ForegroundColor Green