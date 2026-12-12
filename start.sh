#!/usr/bin/env bash
# Rental-LCM macOS 一键启动脚本
# 功能：检测环境 → 安装缺失依赖 → 构建前端 → 启动服务
set -e

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
FRONTEND_DIR="$PROJECT_ROOT/frontend"
VENV_DIR="$BACKEND_DIR/.venv"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info()  { echo -e "${BLUE}[INFO]${NC}  $1"; }
log_ok()    { echo -e "${GREEN}[OK]${NC}    $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_step()  { echo -e "\n${BLUE}━━━ $1 ━━━${NC}"; }

echo ""
echo "========================================"
echo "  Rental-LCM 写字楼租赁管理系统"
echo "  macOS 本地独立版启动器"
echo "========================================"
echo ""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 1: 检查 Python 环境
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
log_step "Step 1/5: 检查 Python 环境"

PYTHON_CMD=""
PYTHON_VERSION_OK=false

# 尝试常见的 Python 命令
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        ver=$("$cmd" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null || echo "0.0")
        major=$(echo "$ver" | cut -d. -f1)
        minor=$(echo "$ver" | cut -d. -f2)
        if [ "$major" -ge 3 ] && [ "$minor" -ge 12 ]; then
            PYTHON_CMD="$cmd"
            PYTHON_VERSION_OK=true
            log_ok "检测到 Python: $("$cmd" --version 2>&1)"
            break
        fi
    fi
done

if [ "$PYTHON_VERSION_OK" = false ]; then
    log_warn "未检测到 Python 3.12+，尝试自动安装..."
    
    if command -v brew &>/dev/null; then
        log_info "使用 Homebrew 安装 Python 3.12..."
        brew install python@3.12
        # 链接到 PATH
        brew link python@3.12 --force 2>/dev/null || true
        PYTHON_CMD="python3"
        log_ok "Python 3.12 安装完成"
    else
        log_error "未找到 Homebrew，请先安装 Homebrew:"
        echo "  /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
        echo "  然后重新运行此脚本"
        exit 1
    fi
fi

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 2: 检查 Node.js 环境
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
log_step "Step 2/5: 检查 Node.js 环境"

NODE_OK=false
if command -v node &>/dev/null; then
    node_ver=$(node --version 2>/dev/null | sed 's/v//' | cut -d. -f1)
    if [ "$node_ver" -ge 18 ]; then
        NODE_OK=true
        log_ok "检测到 Node.js: $(node --version)"
    else
        log_warn "Node.js 版本过低 ($(node --version))，需要 18+"
    fi
fi

if [ "$NODE_OK" = false ]; then
    log_warn "未检测到 Node.js 18+，尝试自动安装..."
    
    if command -v brew &>/dev/null; then
        log_info "使用 Homebrew 安装 Node.js..."
        brew install node@22
        brew link node@22 --force 2>/dev/null || true
        log_ok "Node.js 安装完成"
    else
        log_error "未找到 Homebrew，无法自动安装 Node.js"
        echo "  请手动安装 Node.js 18+ 后重试"
        exit 1
    fi
fi

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 3: 创建虚拟环境并安装依赖
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
log_step "Step 3/5: 配置 Python 虚拟环境"

cd "$BACKEND_DIR"

if [ ! -d "$VENV_DIR" ]; then
    log_info "创建虚拟环境..."
    "$PYTHON_CMD" -m venv .venv
    log_ok "虚拟环境创建完成"
else
    log_ok "虚拟环境已存在，跳过创建"
fi

# 激活虚拟环境
source "$VENV_DIR/bin/activate"

log_info "安装 Python 依赖..."
pip install -q --upgrade pip
pip install -q -r requirements/standalone.txt
log_ok "Python 依赖安装完成"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 4: 构建前端
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
log_step "Step 4/5: 构建前端静态文件"

# 检查前端是否已构建（settings.STATIC_ROOT = backend/static）
STATIC_DIR="$BACKEND_DIR/static"

if [ ! -f "$STATIC_DIR/index.html" ]; then
    log_info "安装前端依赖..."
    cd "$FRONTEND_DIR"
    npm ci --silent
    
    log_info "构建前端（这可能需要几分钟）..."
    npm run build
    
    # 复制前端产物到后端静态目录
    log_info "复制前端产物到 backend/static/..."
    mkdir -p "$STATIC_DIR"
    cp -R "$FRONTEND_DIR/dist/"* "$STATIC_DIR/"
    
    log_ok "前端构建完成"
else
    log_ok "前端已构建，跳过"
fi

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 5: 启动服务
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
log_step "Step 5/5: 启动服务"

cd "$BACKEND_DIR"

echo ""
echo "========================================"
echo "  启动 Rental-LCM 服务..."
echo "========================================"
echo ""
echo "  访问地址: http://127.0.0.1:8000"
echo "  管理员账号: admin"
echo "  管理员密码: CHANGE_ME_ADMIN_PASS"
echo ""
echo "  按 Ctrl+C 停止服务"
echo "========================================"
echo ""

# 设置环境变量并启动
export DJANGO_SETTINGS_MODULE="config.settings.standalone"
export ADMIN_USERNAME="admin"
export ADMIN_INITIAL_PASSWORD="CHANGE_ME_ADMIN_PASS"

# 延迟打开浏览器
(sleep 3 && open "http://127.0.0.1:8000") &

# 启动服务
python standalone_launcher.py
