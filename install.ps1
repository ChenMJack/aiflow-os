# aiflow Windows 一键初始化脚本
# 用法: powershell -ExecutionPolicy Bypass -File .\install.ps1
$ErrorActionPreference = "Stop"
# 强制终端使用 UTF-8，防止中文乱码
chcp 65001 | Out-Null
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "=== aiflow 初始化开始 ===" -ForegroundColor Cyan

# 1. 检查 Python
if (!(Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "❌ 未找到 python，请先安装 Python 3.10+" -ForegroundColor Red
    exit 1
}

# 2. 创建/复用虚拟环境
if (!(Test-Path ".venv")) {
    Write-Host "[1/4] 创建虚拟环境 .venv..." -ForegroundColor Yellow
    python -m venv .venv
} else {
    Write-Host "[1/4] 复用已有的 .venv..." -ForegroundColor Yellow
}

$pythonExe = ".\.venv\Scripts\python.exe"

# 3. 配置镜像并升级基础工具
Write-Host "[2/4] 升级构建工具（使用清华源加速）..." -ForegroundColor Yellow
$env:HF_ENDPOINT="https://hf-mirror.com"
& $pythonExe -m pip install --upgrade pip setuptools wheel -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn

# 4. 安装依赖（带备用源降级）
Write-Host "[3/4] 安装核心与 RAG 依赖（几百兆，请耐心等待）..." -ForegroundColor Yellow
$env:PIP_INDEX_URL="https://pypi.tuna.tsinghua.edu.cn/simple"
$installResult = & $pythonExe -m pip install -e ".[core,dev,rag]"

if ($LASTEXITCODE -ne 0) {
    Write-Host "⚠️ 清华源安装失败，尝试切换阿里云源..." -ForegroundColor Yellow
    $env:PIP_INDEX_URL="https://mirrors.aliyun.com/pypi/simple/"
    & $pythonExe -m pip install -e ".[core,dev,rag]" --trusted-host mirrors.aliyun.com
}

# 5. 验证
Write-Host "[4/4] 验证工具..." -ForegroundColor Yellow
& $pythonExe -m aiflow.cli --version
& $pythonExe -m aiflow.cli serve --check

Write-Host "=== ✅ aiflow 初始化完成 ===" -ForegroundColor Green
