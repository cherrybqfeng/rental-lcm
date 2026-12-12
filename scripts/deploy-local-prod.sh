#!/bin/bash
# 本地生产环境部署脚本
# 用法: ./scripts/deploy-local-prod.sh

set -e

echo "=========================================="
echo "Rental-LCM 本地生产环境部署"
echo "=========================================="

# 进入项目根目录
cd "$(dirname "$0")/.."
PROJECT_ROOT=$(pwd)

echo "项目目录: $PROJECT_ROOT"

# 检查 Docker 是否安装
if ! command -v docker &> /dev/null; then
    echo "错误: Docker 未安装"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "错误: Docker Compose 未安装"
    exit 1
fi

echo ""
echo "Step 1: 清理旧容器和卷 (可选)"
echo "=========================================="
read -p "是否清理旧数据? (y/N): " clean_old
if [[ $clean_old =~ ^[Yy]$ ]]; then
    docker-compose -f deploy/docker-compose.local-prod.yml down -v 2>/dev/null || true
    docker volume rm rental-local-prod_mysql_data rental-local-prod_mongo_data rental-local-prod_backups 2>/dev/null || true
    echo "旧数据已清理"
else
    echo "保留旧数据"
fi

echo ""
echo "Step 2: 构建镜像"
echo "=========================================="
docker-compose -f deploy/docker-compose.local-prod.yml build --no-cache

echo ""
echo "Step 3: 启动服务"
echo "=========================================="
docker-compose -f deploy/docker-compose.local-prod.yml up -d

echo ""
echo "Step 4: 等待数据库就绪"
echo "=========================================="
echo "等待 MySQL 和 MongoDB 启动..."
sleep 10

# 检查 MySQL 健康状态
for i in {1..30}; do
    if docker-compose -f deploy/docker-compose.local-prod.yml exec -T mysql mysqladmin ping -h127.0.0.1 -pCHANGE_ME_ROOT_PASS 2>/dev/null; then
        echo "MySQL 已就绪"
        break
    fi
    echo -n "."
    sleep 2
done

echo ""
echo "Step 5: 执行数据库迁移"
echo "=========================================="
docker-compose -f deploy/docker-compose.local-prod.yml exec backend python manage.py migrate

echo ""
echo "Step 6: 初始化 RBAC 权限和系统管理员"
echo "=========================================="
read -p "是否创建系统管理员账号? (y/N): " create_admin
if [[ $create_admin =~ ^[Yy]$ ]]; then
    read -p "管理员用户名 (默认: admin): " admin_user
    admin_user=${admin_user:-admin}
    read -p "管理员密码 (默认: CHANGE_ME_ADMIN_PASS): " admin_pass
    admin_pass=${admin_pass:-CHANGE_ME_ADMIN_PASS}
    
    export ADMIN_USERNAME=$admin_user
    export ADMIN_INITIAL_PASSWORD=$admin_pass
    
    docker-compose -f deploy/docker-compose.local-prod.yml exec -e ADMIN_USERNAME=$admin_user -e ADMIN_INITIAL_PASSWORD=$admin_pass backend python manage.py seed_rbac --admin
    echo "管理员账号已创建: $admin_user"
else
    echo "跳过管理员创建"
fi

echo ""
echo "Step 7: 检查服务状态"
echo "=========================================="
docker-compose -f deploy/docker-compose.local-prod.yml ps

echo ""
echo "Step 8: 健康检查"
echo "=========================================="
sleep 5
if curl -fsS http://localhost:8000/api/v1/healthz > /dev/null 2>&1; then
    echo "Backend 健康检查通过"
else
    echo "Backend 健康检查未通过，请查看日志"
fi

echo ""
echo "=========================================="
echo "部署完成!"
echo "=========================================="
echo ""
echo "访问地址:"
echo "  前端: http://localhost"
echo "  后端 API: http://localhost:8000"
echo "  MySQL: localhost:3306"
echo "  MongoDB: localhost:27017"
echo ""
echo "管理员账号:"
echo "  用户名: ${ADMIN_USERNAME:-admin}"
echo "  密码: ${ADMIN_INITIAL_PASSWORD:-CHANGE_ME_ADMIN_PASS}"
echo ""
echo "常用命令:"
echo "  查看日志: docker-compose -f deploy/docker-compose.local-prod.yml logs -f"
echo "  停止服务: docker-compose -f deploy/docker-compose.local-prod.yml down"
echo "  查看状态: docker-compose -f deploy/docker-compose.local-prod.yml ps"
echo ""
