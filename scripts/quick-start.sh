#!/bin/bash
# 快速启动本地生产环境
# 用法: ./scripts/quick-start.sh

set -e

cd "$(dirname "$0")/.."

echo "🚀 Rental-LCM 本地生产环境快速启动"
echo "===================================="
echo ""

# 检查环境
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装"
    exit 1
fi

echo "✅ Docker 已安装"

# 构建并启动
echo ""
echo "📦 构建并启动服务..."
docker-compose -f deploy/docker-compose.local-prod.yml up --build -d

# 等待数据库
echo ""
echo "⏳ 等待数据库启动..."
sleep 15

# 执行迁移
echo ""
echo "🔄 执行数据库迁移..."
docker-compose -f deploy/docker-compose.local-prod.yml exec backend python manage.py migrate || echo "迁移可能已执行"

# 初始化管理员
echo ""
echo "👤 创建系统管理员..."
docker-compose -f deploy/docker-compose.local-prod.yml exec -e ADMIN_USERNAME=admin -e ADMIN_INITIAL_PASSWORD=CHANGE_ME_ADMIN_PASS backend python manage.py seed_rbac --admin 2>/dev/null || echo "管理员可能已存在"

# 检查状态
echo ""
echo "✅ 服务状态:"
docker-compose -f deploy/docker-compose.local-prod.yml ps

echo ""
echo "===================================="
echo "🎉 部署完成!"
echo "===================================="
echo ""
echo "🔗 访问地址:"
echo "   前端: http://localhost"
echo "   后端: http://localhost:8000"
echo ""
echo "👤 管理员账号:"
echo "   用户名: admin"
echo "   密码: CHANGE_ME_ADMIN_PASS"
echo ""
echo "📝 常用命令:"
echo "   查看日志: docker-compose -f deploy/docker-compose.local-prod.yml logs -f"
echo "   停止服务: docker-compose -f deploy/docker-compose.local-prod.yml down"
echo "   重启服务: docker-compose -f deploy/docker-compose.local-prod.yml restart"
echo ""
