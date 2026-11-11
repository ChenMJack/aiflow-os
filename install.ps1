# aiflow Windows One-Click Installer
$ErrorActionPreference = "Stop"

Write-Host "=== aiflow Initialization Started ===" -ForegroundColor Cyan

# 1. Check Python
if (!(Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: Python not found. Please install Python 3.10+" -ForegroundColor Red
    exit 1
}

# Set mirrors globally BEFORE venv creation to avoid ensurepip hanging
$env:PIP_INDEX_URL="https://repo.huaweicloud.com/repository/pypi/simple"
$env:PIP_TRUSTED_HOST="repo.huaweicloud.com"
$env:HF_ENDPOINT="https://hf-mirror.com"

# 2. Create/reuse venv
if (!(Test-Path ".venv")) {
    Write-Host "[1/4] Creating virtual environment .venv..." -ForegroundColor Yellow
    python -m venv .venv
} else {
    Write-Host "[1/4] Reusing existing .venv..." -ForegroundColor Yellow
}

$pythonExe = ".\.venv\Scripts\python.exe"

# 3. Upgrade build tools
Write-Host "[2/4] Upgrading build tools..." -ForegroundColor Yellow
& $pythonExe -m pip install --upgrade pip setuptools wheel

# 4. Install dependencies
Write-Host "[3/4] Installing core and RAG dependencies (this may take 5-10 minutes, do NOT press Ctrl+C)..." -ForegroundColor Yellow
$installResult = & $pythonExe -m pip install -e ".[core,dev,rag]"

if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Tsinghua mirror failed, falling back to Aliyun..." -ForegroundColor Yellow
    $env:PIP_INDEX_URL="https://repo.huaweicloud.com/repository/pypi/simple"
    $env:PIP_TRUSTED_HOST="repo.huaweicloud.com"
    & $pythonExe -m pip install -e ".[core,dev,rag]"
}

# 5. Verify
Write-Host "[4/4] Verifying installation..." -ForegroundColor Yellow
& $pythonExe -m aiflow.cli --version
& $pythonExe -m aiflow.cli serve --check

Write-Host "=== aiflow Initialization Complete ===" -ForegroundColor Green
