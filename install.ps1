# aiflow Windows One-Click Installer
$ErrorActionPreference = "Stop"

Write-Host "=== aiflow Initialization Started ===" -ForegroundColor Cyan

# 配置镜像加速与无缓冲输出
$env:PIP_INDEX_URL="https://repo.huaweicloud.com/repository/pypi/simple"
$env:PIP_TRUSTED_HOST="repo.huaweicloud.com"
$env:HF_ENDPOINT="https://hf-mirror.com"
$env:PYTHONUNBUFFERED="1"

# 1. 检查 Python
if (!(Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: Python not found. Please install Python 3.10+" -ForegroundColor Red
    exit 1
}

# 2. 创建虚拟环境
if (!(Test-Path ".venv")) {
    Write-Host "[1/4] Creating virtual environment .venv..." -ForegroundColor Yellow
    python -m venv .venv
} else {
    Write-Host "[1/4] Reusing existing .venv..." -ForegroundColor Yellow
}

$pythonExe = ".\.venv\Scripts\python.exe"

# 3. 升级构建工具
Write-Host "[2/4] Upgrading build tools..." -ForegroundColor Yellow
& $pythonExe -m pip install --upgrade pip setuptools wheel --progress-bar on

# 4. 安装依赖 (核心！强制显示进度条)
Write-Host "[3/4] Installing core and RAG dependencies (watch the progress bars)..." -ForegroundColor Yellow
& $pythonExe -m pip install -e ".[core,dev,rag]" --progress-bar on

# 5. 验证
Write-Host "[4/4] Verifying installation..." -ForegroundColor Yellow
& $pythonExe -m aiflow.cli --version
& $pythonExe -m aiflow.cli serve --check

Write-Host "=== aiflow Initialization Complete ===" -ForegroundColor Green
