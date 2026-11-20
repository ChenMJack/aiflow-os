# aiflow Windows One-Click Installer
param(
    [switch]$WithRag
)
$ErrorActionPreference = "Stop"

Write-Host "=== aiflow Initialization Started ===" -ForegroundColor Cyan

# 无缓冲输出 / HF 镜像（与 pip 源无关）
$env:HF_ENDPOINT = "https://hf-mirror.com"
$env:PYTHONUNBUFFERED = "1"

# 只把镜像/用户源传给本次 pip 调用，不覆盖全局环境
if ($env:PIP_INDEX_URL) {
    $pipIndex = $env:PIP_INDEX_URL
    Write-Host "[install] Using PIP_INDEX_URL=$pipIndex" -ForegroundColor Cyan
} else {
    $pipIndex = "https://repo.huaweicloud.com/repository/pypi/simple"
    Write-Host "[install] PIP_INDEX_URL 未设置，本次安装使用华为云镜像加速；如需默认/私有源，请先设置 `$env:PIP_INDEX_URL" -ForegroundColor Cyan
}
$pipIndexArgs = @("-i", $pipIndex)
try {
    $pipHost = ([System.Uri]$pipIndex).Host
    if ($pipHost) {
        $pipIndexArgs += @("--trusted-host", $pipHost)
    }
} catch {
    # 非标准 URL 时只传 -i，不阻断安装
}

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
& $pythonExe -m pip install --upgrade pip setuptools wheel @pipIndexArgs --progress-bar on

# 4. 安装依赖（默认 core,dev；rag 需 -WithRag 显式启用）
$extras = "core,dev"
if ($WithRag) {
    $extras = "$extras,rag"
}
Write-Host "[3/4] Installing [$extras] dependencies (watch the progress bars)..." -ForegroundColor Yellow
& $pythonExe -m pip install -e ".[$extras]" @pipIndexArgs --progress-bar on

# 5. 验证
Write-Host "[4/4] Verifying installation..." -ForegroundColor Yellow
& $pythonExe -m aiflow.cli --version
& $pythonExe -m aiflow.cli serve --check

Write-Host "=== aiflow Initialization Complete ===" -ForegroundColor Green