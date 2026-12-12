#!/bin/bash
#
# rental-lcm 一键部署脚本
# 用法: ./deploy.sh [prod|local|test]
# 默认部署 prod 环境
#

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 默认环境
ENV=${1:-prod}
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_NAME="rental-lcm"

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查命令是否存在
check_command() {
    if ! command -v "$1" &> /dev/null; then
        log_error "$1 未安装，请先安装"
        exit 1
    fi
}

# 检查 Docker 和 Docker Compose
check_docker() {
    log_info "检查 Docker 环境..."
    check_command docker
    check_command docker-compose

    # 检查 Docker 是否运行
    if ! docker info &> /dev/null; then
        log_error "Docker 服务未运行，请启动 Docker"
        exit 1
    fi

    log_success "Docker 环境检查通过"
}

# 检查目录结构
check_directories() {
    log_info "检查目录结构..."

    # 创建必要的目录
    mkdir -p "${SCRIPT_DIR}/env"
    mkdir -p "${SCRIPT_DIR}/deploy/logs"

    if [ "$ENV" = "prod" ]; then
        mkdir -p "${DATA_DIR:-/data/rental-lcm}/mysql"
        mkdir -p "${DATA_DIR:-/data/rental-lcm}/mongo"
        mkdir -p "${BACKUP_DIR:-/data/rental-lcm/backups}"
        log_info "数据目录: ${DATA_DIR:-/data/rental-lcm}"
    fi

    log_success "目录结构检查完成"
}

# 生成环境变量文件
generate_env() {
    local env_file="${SCRIPT_DIR}/env/${ENV}.env"

    if [ -f "$env_file" ]; then
        log_warn "环境文件已存在: $env_file"
        read -p "是否覆盖? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            log_info "使用现有环境文件"
            return
        fi
    fi

    log_info "生成 ${ENV} 环境配置文件..."

    if [ "$ENV" = "prod" ]; then
        # 生产环境配置
        cat > "$env_file" << 'EOF'
# ============================================================
# rental-lcm 生产环境配置
# 生成时间: GENERATED_TIME
# ============================================================

# -----------------------------------------------------------
# 数据库配置 (MySQL)
# -----------------------------------------------------------
MYSQL_DB=rental_lcm
MYSQL_USER=rental
MYSQL_PASSWORD=CHANGE_ME_MYSQL_PASS
MYSQL_ROOT_PASSWORD=CHANGE_ME_MYSQL_ROOT

# -----------------------------------------------------------
# 数据库配置 (MongoDB)
# -----------------------------------------------------------
MONGO_USER=rental
MONGO_PASSWORD=CHANGE_ME_MONGO_PASS

# -----------------------------------------------------------
# Django 配置
# -----------------------------------------------------------
# Django Secret Key (使用: openssl rand -base64 48)
DJANGO_SECRET_KEY=CHANGE_ME_SECRET_KEY

# 允许访问的域名 (逗号分隔)
DJANGO_ALLOWED_HOSTS=your-domain.com,web

# 公网域名 (用于 Cloudflare Tunnel)
PUBLIC_HOST=your-domain.com

# -----------------------------------------------------------
# 镜像仓库配置
# -----------------------------------------------------------
# 镜像仓库地址 (如: docker.io/username 或 registry.example.com)
REGISTRY=CHANGE_ME_REGISTRY

# 镜像标签 (如: latest, v1.0.0)
IMAGE_TAG=latest

# -----------------------------------------------------------
# Cloudflare Tunnel 配置
# -----------------------------------------------------------
# 在 Cloudflare Zero Trust 控制台创建 Tunnel 后获取
CLOUDFLARE_TUNNEL_TOKEN=CHANGE_ME_TUNNEL_TOKEN

# -----------------------------------------------------------
# 备份配置
# -----------------------------------------------------------
# 数据持久化目录 (宿主机路径)
DATA_DIR=/data/rental-lcm

# 备份文件存储目录
BACKUP_DIR=/data/rental-lcm/backups

# 备份完成通知邮箱
BACKUP_AGE_RECIPIENT=admin@example.com

# -----------------------------------------------------------
# 其他配置
# -----------------------------------------------------------
# 会话有效期 (小时)
SESSION_TTL_HOURS=12

# 日志级别 (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL=INFO
EOF

        # 替换生成时间
        sed -i.bak "s/GENERATED_TIME/$(date '+%Y-%m-%d %H:%M:%S')/" "$env_file" 2>/dev/null || \
        sed -i "s/GENERATED_TIME/$(date '+%Y-%m-%d %H:%M:%S')/" "$env_file"
        rm -f "${env_file}.bak"

        log_warn "请编辑配置文件: $env_file"
        log_info "需要修改的配置项:"
        grep "CHANGE_ME" "$env_file" | sed 's/^/  - /'

        read -p "是否现在编辑? (Y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Nn]$ ]]; then
            log_warn "请先编辑配置文件后再运行部署脚本"
            exit 1
        fi

        # 尝试使用默认编辑器
        ${EDITOR:-nano} "$env_file"

        # 检查是否已修改
        if grep -q "CHANGE_ME" "$env_file"; then
            log_error "配置文件仍有未修改的占位符，请检查: $env_file"
            exit 1
        fi

    elif [ "$ENV" = "local" ]; then
        # 本地开发环境配置
        cat > "$env_file" << 'EOF'
# rental-lcm 本地开发环境配置

# 数据库配置
MYSQL_DB=rental_lcm
MYSQL_USER=rental
MYSQL_PASSWORD=local_password
MYSQL_ROOT_PASSWORD=local_CHANGE_ME_ROOT_PASS
MYSQL_HOST=mysql
MYSQL_PORT=3306

# MongoDB 配置
MONGO_URL=mongodb://mongo:27017
MONGO_DB=rental_lcm_docs

# Django 配置
DJANGO_SECRET_KEY=local-dev-secret-key-change-me
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DEBUG=True

# 镜像标签
IMAGE_TAG=latest
EOF

    else
        log_error "不支持的环境: $ENV"
        log_info "支持的环境: prod, local"
        exit 1
    fi

    log_success "环境配置文件已生成: $env_file"
}

# 构建镜像
build_images() {
    log_info "构建 Docker 镜像..."

    # 加载环境变量
    local env_file="${SCRIPT_DIR}/env/${ENV}.env"
    if [ -f "$env_file" ]; then
        export $(grep -v '^#' "$env_file" | xargs)
    fi

    # 检查镜像仓库是否设置
    if [ -z "$REGISTRY" ] || [ "$REGISTRY" = "CHANGE_ME_REGISTRY" ]; then
        if [ "$ENV" = "prod" ]; then
            log_error "未设置镜像仓库地址 (REGISTRY)"
            log_info "本地测试可使用: docker.io/$(whoami)"
            read -p "请输入镜像仓库地址: " REGISTRY
            if [ -z "$REGISTRY" ]; then
                log_error "镜像仓库地址不能为空"
                exit 1
            fi
            # 更新环境文件
            sed -i.bak "s|CHANGE_ME_REGISTRY|$REGISTRY|" "$env_file" 2>/dev/null || \
            sed -i "s|CHANGE_ME_REGISTRY|$REGISTRY|" "$env_file"
            rm -f "${env_file}.bak"
        else
            REGISTRY="local"
        fi
    fi

    # 构建后端镜像
    log_info "构建后端镜像: ${REGISTRY}/${PROJECT_NAME}-backend:${IMAGE_TAG}"
    docker build -t "${REGISTRY}/${PROJECT_NAME}-backend:${IMAGE_TAG}" \
        -f "${SCRIPT_DIR}/backend/Dockerfile" \
        "${SCRIPT_DIR}/backend"

    # 构建前端镜像
    log_info "构建前端镜像: ${REGISTRY}/${PROJECT_NAME}-web:${IMAGE_TAG}"
    docker build -t "${REGISTRY}/${PROJECT_NAME}-web:${IMAGE_TAG}" \
        -f "${SCRIPT_DIR}/frontend/Dockerfile" \
        "${SCRIPT_DIR}/frontend"

    log_success "镜像构建完成"
}

# 推送镜像
push_images() {
    if [ "$ENV" = "prod" ]; then
        log_info "推送镜像到仓库..."

        local env_file="${SCRIPT_DIR}/env/${ENV}.env"
        export $(grep -v '^#' "$env_file" | xargs)

        docker push "${REGISTRY}/${PROJECT_NAME}-backend:${IMAGE_TAG}"
        docker push "${REGISTRY}/${PROJECT_NAME}-web:${IMAGE_TAG}"

        log_success "镜像推送完成"
    fi
}

# 启动服务
start_services() {
    log_info "启动服务..."

    local compose_file="${SCRIPT_DIR}/deploy/docker-compose.${ENV}.yml"
    local env_file="${SCRIPT_DIR}/env/${ENV}.env"

    if [ ! -f "$compose_file" ]; then
        log_error "Docker Compose 文件不存在: $compose_file"
        exit 1
    fi

    # 加载环境变量
    export $(grep -v '^#' "$env_file" | xargs)

    # 停止旧服务
    log_info "停止旧服务..."
    docker-compose -f "$compose_file" -p "${PROJECT_NAME}-${ENV}" down 2>/dev/null || true

    # 启动新服务
    log_info "启动新服务..."
    docker-compose --env-file "$env_file" -f "$compose_file" -p "${PROJECT_NAME}-${ENV}" up -d

    log_success "服务启动完成"
}

# 等待服务健康
wait_for_health() {
    log_info "等待服务健康检查..."

    local max_attempts=30
    local attempt=1

    while [ $attempt -le $max_attempts ]; do
        if curl -sf http://127.0.0.1:8000/api/v1/healthz &> /dev/null; then
            log_success "服务健康检查通过"
            return 0
        fi

        log_info "等待服务就绪... ($attempt/$max_attempts)"
        sleep 5
        attempt=$((attempt + 1))
    done

    log_error "服务健康检查失败"
    return 1
}

# 数据库迁移
run_migrations() {
    log_info "执行数据库迁移..."

    local compose_file="${SCRIPT_DIR}/deploy/docker-compose.${ENV}.yml"
    local env_file="${SCRIPT_DIR}/env/${ENV}.env"

    # 等待数据库就绪
    log_info "等待数据库就绪..."
    sleep 10

    # 执行迁移
    docker-compose --env-file "$env_file" -f "$compose_file" \
        exec backend python manage.py migrate --noinput

    log_success "数据库迁移完成"
}

# 初始化数据
seed_data() {
    log_info "初始化系统数据..."

    local compose_file="${SCRIPT_DIR}/deploy/docker-compose.${ENV}.yml"
    local env_file="${SCRIPT_DIR}/env/${ENV}.env"

    # 初始化 RBAC
    docker-compose --env-file "$env_file" -f "$compose_file" \
        exec backend python manage.py seed_rbac

    # 如果指定了管理员账号，则创建
    if [ -n "$ADMIN_USERNAME" ] && [ -n "$ADMIN_PASSWORD" ]; then
        log_info "创建管理员账号: $ADMIN_USERNAME"
        docker-compose --env-file "$env_file" -f "$compose_file" \
            exec -e ADMIN_USERNAME="$ADMIN_USERNAME" \
            -e ADMIN_INITIAL_PASSWORD="$ADMIN_PASSWORD" \
            backend python manage.py seed_rbac --admin
    fi

    log_success "系统数据初始化完成"
}

# 显示部署结果
show_result() {
    echo
    echo "============================================================"
    log_success "部署完成!"
    echo "============================================================"
    echo
    echo "  环境: ${ENV}"
    echo "  项目路径: ${SCRIPT_DIR}"
    echo

    if [ "$ENV" = "prod" ]; then
        local env_file="${SCRIPT_DIR}/env/${ENV}.env"
        export $(grep -v '^#' "$env_file" | grep "PUBLIC_HOST" | xargs)
        echo "  访问地址: https://${PUBLIC_HOST}"
    else
        echo "  后端地址: http://127.0.0.1:8000"
        echo "  前端地址: http://127.0.0.1:5173"
    fi

    echo
    echo "  常用命令:"
    echo "    查看日志: docker-compose -f ${compose_file} logs -f"
    echo "    停止服务: docker-compose -f ${compose_file} down"
    echo "    重启服务: docker-compose -f ${compose_file} restart"
    echo
    echo "============================================================"
}

# 主函数
main() {
    echo
    echo "============================================================"
    echo "           rental-lcm 一键部署脚本"
    echo "============================================================"
    echo
    echo "  部署环境: ${ENV}"
    echo "  项目路径: ${SCRIPT_DIR}"
    echo
    echo "============================================================"
    echo

    # 步骤 1: 检查 Docker
    check_docker

    # 步骤 2: 检查目录
    check_directories

    # 步骤 3: 生成/检查环境变量
    generate_env

    # 步骤 4: 构建镜像
    if [ "$ENV" = "prod" ]; then
        read -p "是否构建镜像? (Y/n): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Nn]$ ]]; then
            build_images

            read -p "是否推送镜像? (Y/n): " -n 1 -r
            echo
            if [[ ! $REPLY =~ ^[Nn]$ ]]; then
                push_images
            fi
        fi
    fi

    # 步骤 5: 启动服务
    start_services

    # 步骤 6: 等待服务就绪
    if [ "$ENV" = "prod" ]; then
        if wait_for_health; then
            # 步骤 7: 数据库迁移
            run_migrations

            # 步骤 8: 初始化数据
            read -p "是否初始化系统数据? (Y/n): " -n 1 -r
            echo
            if [[ ! $REPLY =~ ^[Nn]$ ]]; then
                seed_data
            fi
        fi
    fi

    # 显示结果
    show_result
}

# 捕获错误
trap 'log_error "部署脚本执行失败，请检查日志"' ERR

# 运行主函数
main
