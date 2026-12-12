# build_exe.ps1 - Rental-LCM Windows 独立版构建脚本
# 使用方法：在项目根目录运行 PowerShell，执行此脚本
#
# 前置条件：
#   - 已安装 Python 3.12（添加到 PATH）
#   - 已安装 Node.js 18+（添加到 PATH）
#   - Windows 系统

param(
    [switch]$SkipFrontend,
    [switch]$SkipTest
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$DistDir = Join-Path $BackendDir "static_dist"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Rental-LCM 独立版构建脚本" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "项目根目录: $ProjectRoot"
Write-Host ""

# ── Step 1: 构建前端 ──
if (-not $SkipFrontend) {
    Write-Host "[1/5] 构建前端静态文件..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    try {
        npm ci
        npm run build
        if (-not (Test-Path (Join-Path $FrontendDir "dist"))) {
            throw "前端构建失败：dist/ 目录不存在"
        }
    } finally {
        Pop-Location
    }

    # 复制前端产物到后端静态目录
    Write-Host "[2/5] 复制前端产物到 backend/static_dist/..." -ForegroundColor Yellow
    if (Test-Path $DistDir) {
        Remove-Item $DistDir -Recurse -Force
    }
    New-Item -Path $DistDir -ItemType Directory | Out-Null
    Copy-Item (Join-Path $FrontendDir "dist\*") -Destination $DistDir -Recurse -Force
} else {
    Write-Host "[1/5] 跳过前端构建（--SkipFrontend）" -ForegroundColor Gray
    Write-Host "[2/5] 使用已存在的 static_dist/" -ForegroundColor Gray
}

# ── Step 3: 安装 Python 依赖 ──
Write-Host "[3/5] 安装 Python 依赖..." -ForegroundColor Yellow
Push-Location $BackendDir
try {
    # 创建虚拟环境（如果不存在）
    if (-not (Test-Path ".venv")) {
        python -m venv .venv
    }
    # 安装依赖
    .venv\Scripts\pip install -r requirements\standalone.txt
    .venv\Scripts\pip install pyinstaller
} finally {
    Pop-Location
}

# ── Step 4: 运行测试（可选）──
if (-not $SkipTest) {
    Write-Host "[4/5] 运行后端测试..." -ForegroundColor Yellow
    Push-Location $BackendDir
    try {
        .venv\Scripts\python -m pytest --tb=short
    } finally {
        Pop-Location
    }
} else {
    Write-Host "[4/5] 跳过测试（--SkipTest）" -ForegroundColor Gray
}

# ── Step 5: 运行 PyInstaller ──
Write-Host "[5/5] 打包为 exe..." -ForegroundColor Yellow
Push-Location $BackendDir
try {
    .venv\Scripts\pyinstaller build_exe.spec --clean --noconfirm
} finally {
    Pop-Location
}

$ExePath = Join-Path $BackendDir "dist\rental-lcm.exe"
if (Test-Path $ExePath) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "  打包成功！" -ForegroundColor Green
    Write-Host "  可执行文件: $ExePath" -ForegroundColor Green
    Write-Host "  直接双击即可运行" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
} else {
    throw "打包失败：未找到 $ExePath"
}
