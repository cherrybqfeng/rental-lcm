@echo off
chcp 65001 >nul
title Rental-LCM 一键打包工具

setlocal enabledelayedexpansion

echo ========================================
echo   Rental-LCM 一键打包工具
echo   目标：生成独立的 rental-lcm.exe
echo ========================================
echo.

set "SCRIPT_DIR=%~dp0"
set "PROJECT_ROOT=%SCRIPT_DIR%.."
set "PYTHON_DIR=%PROJECT_ROOT%\.build\python"
set "NODE_DIR=%PROJECT_ROOT%\.build\nodejs"
set "VENV_DIR=%PROJECT_ROOT%\.build\venv"

REM ── Step 0: 检查/安装 Python 3.12 ──
echo [0/6] 检查 Python 环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo       未检测到 Python，准备自动安装...
    call :install_python
    if errorlevel 1 (
        echo [错误] Python 安装失败，请手动安装 Python 3.12
        pause
        exit /b 1
    )
    echo       Python 安装完成！请重新运行此脚本。
    pause
    exit /b 0
)

python -c "import sys; exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if errorlevel 1 (
    echo       检测到 Python 版本低于 3.12，准备安装 Python 3.12...
    call :install_python
    if errorlevel 1 (
        echo [错误] Python 安装失败
        pause
        exit /b 1
    )
    echo       Python 安装完成！请重新运行此脚本。
    pause
    exit /b 0
)

echo       Python 版本: 
python --version
echo.

REM ── Step 1: 检查/安装 Node.js ──
echo [1/6] 检查 Node.js 环境...
node --version >nul 2>&1
if errorlevel 1 (
    echo       未检测到 Node.js，准备自动安装...
    call :install_node
    if errorlevel 1 (
        echo [错误] Node.js 安装失败，请手动安装 Node.js 18+
        pause
        exit /b 1
    )
    echo       Node.js 安装完成！请重新运行此脚本。
    pause
    exit /b 0
)

echo       Node.js 版本: 
node --version
echo.

REM ── Step 2: 构建前端 ──
echo [2/6] 构建前端静态文件...
cd /d "%PROJECT_ROOT%\frontend"
if not exist node_modules (
    echo       安装前端依赖...
    call npm ci
) else (
    echo       前端依赖已存在，跳过安装
)

echo       运行构建...
call npm run build
if errorlevel 1 (
    echo [错误] 前端构建失败
    pause
    exit /b 1
)

REM 复制前端产物到 backend/static_dist/
echo       复制前端产物...
if not exist "%PROJECT_ROOT%\backend\static_dist" mkdir "%PROJECT_ROOT%\backend\static_dist"
xcopy /E /Y /Q "%PROJECT_ROOT%\frontend\dist\*" "%PROJECT_ROOT%\backend\static_dist\"
echo       前端构建完成
echo.

REM ── Step 3: 创建虚拟环境并安装依赖 ──
echo [3/6] 安装 Python 依赖...
if not exist "%VENV_DIR%" (
    echo       创建虚拟环境...
    python -m venv "%VENV_DIR%"
)

echo       激活虚拟环境并安装依赖...
call "%VENV_DIR%\Scripts\activate.bat"
cd /d "%PROJECT_ROOT%\backend"
pip install -q -r requirements\standalone.txt
pip install -q pyinstaller
echo       依赖安装完成
echo.

REM ── Step 4: 运行测试 ──
echo [4/6] 运行后端测试...
python -m pytest --tb=short
if errorlevel 1 (
    echo [警告] 部分测试失败，但继续打包...
) else (
    echo       测试通过
)
echo.

REM ── Step 5: 打包为 exe ──
echo [5/6] 打包为 exe（这可能需要几分钟）...
cd /d "%PROJECT_ROOT%\backend"
pyinstaller build_exe.spec --clean --noconfirm
if errorlevel 1 (
    echo [错误] PyInstaller 打包失败
    pause
    exit /b 1
)

REM ── Step 6: 完成 ──
echo [6/6] 检查产物...
set "EXE_PATH=%PROJECT_ROOT%\backend\dist\rental-lcm.exe"
if exist "%EXE_PATH%" (
    echo.
    echo ========================================
    echo   打包成功！
    echo   可执行文件: %EXE_PATH%
    echo ========================================
    echo.
    echo 双击即可运行，无需安装任何软件
    echo.
) else (
    echo [错误] 未找到生成的 exe 文件
    pause
    exit /b 1
)

pause
exit /b 0

REM ── 子程序：安装 Python ──
:install_python
echo       [子程序] 下载 Python 3.12 嵌入式包...
set "PYTHON_ZIP=%TEMP%\python312-embed.zip"
set "PYTHON_DIR=%PROJECT_ROOT%\.build\python"

REM 使用 Python 嵌入式包（无需安装程序）
powershell -Command "Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.12.0/python-3.12.0-embed-amd64.zip' -OutFile '%PYTHON_ZIP%'"
if errorlevel 1 exit /b 1

echo       [子程序] 解压 Python...
if exist "%PYTHON_DIR%" rmdir /S /Q "%PYTHON_DIR%"
mkdir "%PYTHON_DIR%"
powershell -Command "Expand-Archive -Path '%PYTHON_ZIP%' -DestinationPath '%PYTHON_DIR%' -Force"

REM 配置 pth 文件
echo. > "%PYTHON_DIR%\python312._pth"
echo import site >> "%PYTHON_DIR%\python312._pth"

REM 安装 pip
echo       [子程序] 安装 pip...
powershell -Command "Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%PYTHON_DIR%\get-pip.py'"
"%PYTHON_DIR%\python.exe" "%PYTHON_DIR%\get-pip.py" --quiet
if errorlevel 1 exit /b 1

echo       [子程序] Python 安装完成: %PYTHON_DIR%
exit /b 0

REM ── 子程序：安装 Node.js ──
:install_node
echo       [子程序] 下载 Node.js 18...
set "NODE_ZIP=%TEMP%\nodejs.zip"
set "NODE_DIR=%PROJECT_ROOT%\.build\nodejs"

powershell -Command "Invoke-WebRequest -Uri 'https://nodejs.org/dist/v18.17.1/node-v18.17.1-win-x64.zip' -OutFile '%NODE_ZIP%'"
if errorlevel 1 exit /b 1

echo       [子程序] 解压 Node.js...
if exist "%NODE_DIR%" rmdir /S /Q "%NODE_DIR%"
mkdir "%NODE_DIR%"
powershell -Command "Expand-Archive -Path '%NODE_ZIP%' -DestinationPath '%NODE_DIR%' -Force"

echo       [子程序] Node.js 安装完成: %NODE_DIR%
exit /b 0
