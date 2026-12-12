@echo off
chcp 65001 >nul
title Rental-LCM 写字楼租赁管理系统

echo ========================================
echo   Rental-LCM 本地独立版启动器
echo ========================================
echo.

REM 检查 Python 是否可用
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请安装 Python 3.12 并添加到 PATH
    pause
    exit /b 1
)

REM 检查虚拟环境是否存在
if not exist "backend\.venv" (
    echo [1/4] 创建虚拟环境...
    cd backend
    python -m venv .venv
    cd ..
) else (
    echo [1/4] 虚拟环境已存在，跳过创建
)

REM 激活虚拟环境
echo [2/4] 激活虚拟环境...
call backend\.venv\Scripts\activate.bat

REM 安装依赖
echo [3/4] 检查并安装依赖...
cd backend
pip install -q -r requirements\standalone.txt
cd ..

REM 构建前端（如果未构建）
if not exist "backend\static_dist\index.html" (
    echo [4/4] 构建前端...
    cd frontend
    call npm ci
    call npm run build
    if not exist "..\backend\static_dist" mkdir ..\backend\static_dist
    xcopy /E /Y /Q dist\* ..\backend\static_dist\
    cd ..
) else (
    echo [4/4] 前端已构建，跳过
)

echo.
echo ========================================
echo   启动服务...
echo ========================================
echo.

REM 启动 Django 服务
cd backend
python standalone_launcher.py

pause
